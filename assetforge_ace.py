"""Asset Forge's local ComfyUI nodes for ACE-Step 1.5."""
import json
import math
import re
import time
import logging
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

_HERE = Path(__file__).resolve().parent
_PROJECT = _HERE.parents[2] if _HERE.name == "custom_nodes" else _HERE
_REFERENCES = _PROJECT/"state"/"music_references"
# Standalone ComfyUI module. Match EmptyAceStep1.5LatentAudio and engine.ACE_MAX_SECONDS.
ACE_MAX_SECONDS = 1000


class AceReferenceAudio:
    """Encode a local reference in bounded windows with context on both sides."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"vae": ("VAE",), "reference_id": ("STRING",),
                             "mode": (["timbre", "cover"],),
                             "start": ("FLOAT", {"default": 0, "min": 0, "max": ACE_MAX_SECONDS-1}),
                             "seconds": ("FLOAT", {"default": 30, "min": 1, "max": ACE_MAX_SECONDS})}}

    RETURN_TYPES = ("LATENT",)
    FUNCTION = "encode"
    CATEGORY = "audio/assetforge"

    def encode(self, vae, reference_id, mode, start, seconds):
        if not re.fullmatch("[a-f0-9]{32}", reference_id):
            raise ValueError("Invalid reference ID")
        path = _REFERENCES/(reference_id+".wav")
        if not path.is_file() or path.resolve().parent != _REFERENCES.resolve():
            raise ValueError("참고 음원을 찾을 수 없습니다. 다시 업로드하세요.")
        if vae.downscale_ratio != 1920 or getattr(vae, "audio_sample_rate", None) != 48000:
            raise ValueError("ACE-Step 1.5 VAE가 필요합니다.")
        rate, hop = 48000, 1920
        pieces = []
        peak = 0
        with sf.SoundFile(path) as src, torch.random.fork_rng():
            if src.samplerate != rate or src.channels != 2:
                raise ValueError("참고 음원의 저장 형식이 올바르지 않습니다.")
            # The audio VAE samples its posterior. Keep repeated encodes stable
            # without changing the random state used by the music sampler.
            torch.manual_seed(0)
            clip = None
            if mode == "timbre":
                src.seek(round(start*rate))
                clip = src.read(30*rate, dtype="float32", always_2d=True)
                if len(clip) < rate:
                    raise ValueError("음색 참고 구간이 너무 짧습니다.")
                if len(clip) < 30*rate:
                    clip = np.tile(clip, (1+30*rate//len(clip), 1))[:30*rate]
                length = len(clip)
            else:
                length = min(round(seconds*rate), src.frames)
                length += -length % hop
            for left in range(0, length, 12*rate):
                right = min(left+12*rate, length)
                begin, end = max(0, left-rate), min(length, right+rate)
                if clip is None:
                    src.seek(begin)
                    block = src.read(end-begin, dtype="float32", always_2d=True, fill_value=0)
                else:
                    block = clip[begin:end]
                peak = max(peak, np.abs(block).max())
                latent = vae.encode(torch.from_numpy(block).unsqueeze(0))
                pieces.append(latent[:, :, (left-begin)//hop:(right-begin)//hop])
        if peak < 1e-4:
            raise ValueError("참고 구간이 무음입니다. 재생 위치를 바꿔 주세요.")
        samples = torch.cat(pieces, dim=2)
        if samples.shape != (1, 64, length//hop) or not torch.isfinite(samples).all():
            raise ValueError("참고 음원을 인코딩하지 못했습니다.")
        return ({"samples": samples},)


class AceReferenceTimbre:
    """Condition only ACE's timbre encoder, leaving its music codes untouched."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("MODEL",), "latent": ("LATENT",),
                             "strength": ("FLOAT", {"default": .8, "min": .01, "max": 1.0})}}

    RETURN_TYPES = ("MODEL",)
    FUNCTION = "patch"
    CATEGORY = "audio/assetforge"

    def patch(self, model, latent, strength):
        patched = model.clone()
        path = "diffusion_model.encoder.timbre_encoder.forward"
        original = patched.get_model_object(path)
        reference = latent["samples"].movedim(1, -1)

        def with_reference(refer_audio_acoustic_hidden_states_packed, refer_audio_order_mask,
                           attention_mask=None):
            x = refer_audio_acoustic_hidden_states_packed
            ref = reference.to(x).expand(x.shape[0], -1, -1)
            sound, mask = original(ref, refer_audio_order_mask)
            if strength < 1:
                neutral, _ = original(x, refer_audio_order_mask, attention_mask)
                sound = torch.lerp(neutral, sound, strength)
            return sound, mask

        patched.add_object_patch(path, with_reference)
        return (patched,)


class AceOpening:
    """Plan just the first bars with a lyric-independent instrumental brief."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"clip": ("CLIP",), "tags": ("STRING",), "lyrics": ("STRING",),
                             "seed": ("INT", {"min": 0, "max": 2147483647}),
                             "bpm": ("INT", {"min": 30, "max": 300}),
                             "timesignature": ("STRING",), "keyscale": ("STRING",),
                             "length": ("INT", {"min": 5, "max": 40})}}

    RETURN_TYPES = ("ASSETFORGE_ACE_OPENING",)
    FUNCTION = "encode"
    CATEGORY = "audio/assetforge"

    def encode(self, clip, tags, lyrics, seed, bpm, timesignature, keyscale, length):
        # Describe an opening to a full track, not a standalone five-second jingle.
        tokens = clip.tokenize(tags, lyrics=lyrics, seed=seed, bpm=bpm, duration=120,
                               timesignature=int(timesignature), keyscale=keyscale, language="unknown",
                               generate_audio_codes=True, min_tokens=length, max_tokens=length,
                               cfg_scale=2.0, temperature=.85, top_p=.9, top_k=0, min_p=0.0)
        if tokens["lm_metadata"]["min_tokens"] != length:
            raise ValueError("ACE-Step 도입부 길이 설정을 확인해 주세요.")
        codes = clip.encode_from_tokens_scheduled(tokens)[0][1]["audio_codes"][0]
        if len(codes) != length:
            raise ValueError("ACE-Step 도입부 길이가 예상과 다릅니다.")
        return (tuple(codes),)


def plan_movements(clip, tokens, options, blueprint, opening, start, end):
    """Continue a rolling music-code prefix. XL decodes one continuous timeline."""
    expected = tokens["lm_metadata"]["min_tokens"]
    stages = blueprint["stages"]
    context = blueprint["context"]
    if (len(stages) not in (5,6) or stages[-1]["end"]!=expected or not 1<=context<=60 or
            not all(isinstance(s["end"],int) for s in stages)):
        raise ValueError("ACE-Step 구간 길이를 확인해 주세요.")
    codes = list(opening or ())
    for i,stage in enumerate(stages):
        count = stage["end"]-len(codes)
        if not 0<count<=expected-len(codes):
            raise ValueError("ACE-Step 구간 순서를 확인해 주세요.")
        # Shorten the history entering the bridge to let the previous groove
        # give way. Preserve the shared opening in full on both drafts.
        history = len(codes) if i==0 else (max(1,context//2) if i==2 else context)
        prefix = [(start+code,1.0) for code in codes[-history:]]
        last = i==len(stages)-1
        # Leave room beyond the cut to discourage an outro at every boundary.
        remaining = min(100,expected-stage["end"])
        duration = math.ceil((len(prefix)+count+remaining)/5)
        local = dict(options,lyrics=stage["lyrics"],duration=duration,
                     seed=(options["seed"]+i*65537)%2147483648)
        prompt = 'Instrumental. '+blueprint["style"]+'. '+stage["direction"]
        part = clip.tokenize(prompt,**local)
        for name in ("lm_prompt","lm_prompt_negative"):
            part[name] = [part[name][0]+prefix]
        part["lm_metadata"].update(min_tokens=count,max_tokens=count)
        if last:
            # Keep global conditioning for synthesis, not the ending's timbre.
            part["qwen3_06b"] = tokens["qwen3_06b"]
            part["lyrics"] = tokens["lyrics"]
        result = clip.encode_from_tokens_scheduled(part)
        generated = result[0][1]["audio_codes"][0]
        if len(generated)!=count or not all(0<=code<end-start for code in generated):
            raise ValueError("ACE-Step 구간 기획 코드가 올바르지 않습니다.")
        codes.extend(generated)
    for _,extra in result:
        extra["audio_codes"] = [codes]
    return result


class AceContinue:
    """Keep the music plan independent of the final mix and share optional intro codes."""

    @classmethod
    def INPUT_TYPES(cls):
        fields = dict(AceOpening.INPUT_TYPES()["required"])
        fields.pop("length")
        fields.update(language=("STRING",),
                      duration=("FLOAT", {"min": 10, "max": ACE_MAX_SECONDS}), cfg_scale=("FLOAT",),
                      temperature=("FLOAT",), top_p=("FLOAT",), top_k=("INT",), min_p=("FLOAT",))
        return {"required": fields, "optional": {"opening": ("ASSETFORGE_ACE_OPENING",),
                                                  "mix_tags": ("STRING", {"default": ""}),
                                                  "movements": ("STRING", {"default": ""}),
                                                  "instrumental_mix": ("BOOLEAN", {"default": False})}}

    RETURN_TYPES = ("CONDITIONING",)
    FUNCTION = "encode"
    CATEGORY = "audio/assetforge"

    def encode(self, clip, tags, timesignature, opening=None, mix_tags="", instrumental_mix=False,
               movements="", **settings):
        options = dict(settings, timesignature=int(timesignature), generate_audio_codes=True)
        tokens = clip.tokenize(tags, **options)
        if mix_tags:
            # Change only the mix caption. Both encoders need the distinct
            # playing directions for each instrumental section and reprise.
            mix = clip.tokenize(mix_tags, **options)
            tokens["qwen3_06b"] = mix["qwen3_06b"]
        if opening is None and not movements:
            return (clip.encode_from_tokens_scheduled(tokens),)

        from inspect import signature
        from comfy.text_encoders.ace15 import sample_manual_loop_no_classes

        # The ACE tokenizer exposes relative audio codes. The LM prompt uses vocabulary IDs.
        params = signature(sample_manual_loop_no_classes).parameters
        start = params["audio_start_id"].default
        end = params["audio_end_id"].default
        if opening is not None and (not opening or not all(0 <= code < end-start for code in opening)):
            raise ValueError("잘못된 ACE-Step 도입부 코드입니다.")
        if movements and instrumental_mix:
            return (plan_movements(clip,tokens,options,json.loads(movements),opening,start,end),)
        if opening is None:
            return (clip.encode_from_tokens_scheduled(tokens),)
        meta = tokens["lm_metadata"]
        expected = meta["min_tokens"]
        if expected <= len(opening):
            raise ValueError("도입부보다 긴 곡을 선택해 주세요.")
        prefix = [(start + code, 1.0) for code in opening]
        for name in ("lm_prompt", "lm_prompt_negative"):
            tokens[name] = [tokens[name][0] + prefix]
        meta["min_tokens"] = meta["max_tokens"] = expected - len(opening)
        # The text and lyrics encoders keep the requested full duration and language.
        result = clip.encode_from_tokens_scheduled(tokens)
        for _, extra in result:
            codes = list(opening) + extra["audio_codes"][0]
            if len(codes) != expected:
                raise ValueError("ACE-Step 곡 구성 길이가 예상과 다릅니다.")
            extra["audio_codes"] = [codes]
        return (result,)


class _AceConditions:
    """One sampler invocation, one fixed positive and its ConditioningZeroOut."""

    def __init__(self, diffusion):
        self.diffusion = diffusion
        self.original = diffusion.prepare_condition
        self.inputs = None
        self.order = None
        self.cache = {}
        self.preparations = self.paired = self.single = 0
        self.split = False

    def prepare(self,*args,**kwargs):
        if self.order is None:
            return self.original(*args,**kwargs)
        # The native ACE prepare_condition replaces src_latents with LM hints
        # or reference audio in all three cover modes. Only the decoder needs
        # the changing noise. Evaluate the encoders at batch size one.
        order = self.order
        if order not in self.cache:
            if not self.cache:
                def first(v):
                    return v[:1] if torch.is_tensor(v) and v.ndim else v
                hidden,mask,context = self.original(*(first(v) for v in args),
                                                     **{k:first(v) for k,v in kwargs.items()})
                self.preparations += 1
                # Native forward replaces the negative hidden states in-place.
                # Keep separate storage to protect the positive cache.
                null = self.diffusion.null_condition_emb.to(hidden).expand_as(hidden).clone()
                self.cache[(0,)] = (hidden,mask,context)
                self.cache[(1,)] = (null,mask,context)
            if len(order)==2:
                self.cache[order] = tuple(None if a is None else torch.cat((a,b),dim=0)
                                          for a,b in zip(self.cache[order[:1]],self.cache[order[1:]]))
        return self.cache[order]

    def forward(self,apply,params):
        order = tuple(params['cond_or_uncond'])
        if order not in ((0,),(1,),(0,1),(1,0)) or len(order)!=params['input'].shape[0]:
            raise RuntimeError('Unsupported ACE guidance batch')
        self.order = order
        try:
            output = apply(params['input'],params['timestep'],**params['c'])
            if len(order)==2:
                self.paired += 1
            else:
                self.single += 1
            return output
        finally:
            self.order = None

    def compatible(self,positive,negative):
        if self.inputs is not None:
            return positive is self.inputs[0] and negative is self.inputs[1]
        flag = 'replace_with_null_embeds'
        if (flag in positive or set(negative)!=set(positive)|{flag}
                or negative[flag].cond is not True or 'refer_audio' not in positive):
            return False
        for key in positive:
            a,b = positive[key].cond,negative[key].cond
            if key in ('c_crossattn','lyric_embed'):
                if a.shape!=b.shape:
                    return False
            elif torch.is_tensor(a):
                if a is not b and not torch.equal(a,b):
                    return False
            elif a!=b:
                return False
        self.inputs = (positive,negative)
        return True

    def calculate(self,params):
        import comfy.model_management as mm
        from comfy.samplers import calc_cond_batch
        model,conds = params['model'],params['conds']
        options = params['model_options']
        # Let Comfy's own VRAM estimator decide whether to pack both branches.
        # Keep its area handling, APG, noise, scheduler and number of steps.
        if (self.diffusion.prepare_condition==self.prepare and len(conds)==2
                and all(c and len(c)==1 for c in conds)
                and not options.get('model_function_wrapper')
                and self.compatible(conds[0][0]['model_conds'],conds[1][0]['model_conds'])):
            shared = conds[0][0]['model_conds']
            neg = dict(conds[1][0],model_conds=shared)
            options = dict(options,model_function_wrapper=self.forward)
            if not self.split:
                try:
                    return calc_cond_batch(model,[conds[0],[neg]],params['input'],params['sigma'],options)
                except Exception as exc:
                    if not mm.is_oom(exc):
                        raise
                    self.split = True
                    logging.warning('ACE: retrying current step in separate passes after OOM')
                mm.soft_empty_cache()
            # Distinct keys force separate passes. Keep positive text for the
            # first preparation even when Comfy evaluates the null row first.
            flag = 'replace_with_null_embeds'
            neg['model_conds'] = {**shared,flag:conds[1][0]['model_conds'][flag]}
            conds = [conds[0],[neg]]
        return calc_cond_batch(model,conds,params['input'],params['sigma'],options)


class AceCachedSampler:
    """Keep the original KSampler, with local ACE-only fixed conditioning."""

    @classmethod
    def INPUT_TYPES(cls):
        from nodes import KSampler
        return KSampler.INPUT_TYPES()

    RETURN_TYPES = ('LATENT',)
    FUNCTION = 'sample'
    CATEGORY = 'audio/assetforge'

    def sample(self,model,**inputs):
        from nodes import KSampler
        import comfy.model_management as mm
        started = time.perf_counter()
        sampler = KSampler()
        diffusion = model.get_model_object('diffusion_model')
        cache = None
        fallback = False
        result = None
        if (type(diffusion).__name__=='AceStepConditionGenerationModel'
                and inputs['latent_image']['samples'].shape[0]==1 and inputs['cfg']>1
                and not model.model_options.get('sampler_calc_cond_batch_function')
                and hasattr(diffusion,'prepare_condition') and hasattr(diffusion,'null_condition_emb')):
            cache = _AceConditions(diffusion)
            cache.original = model.get_model_object('diffusion_model.prepare_condition')
            patched = model.clone()
            patched.add_object_patch('diffusion_model.prepare_condition',cache.prepare)
            patched.set_model_sampler_calc_cond_batch_function(cache.calculate)
            try:
                result = sampler.sample(model=patched,**inputs)
            except Exception as exc:
                if not isinstance(exc,(TypeError,AttributeError,KeyError,IndexError)):
                    raise
                logging.warning('ACE optimized sampler unavailable, retrying stock KSampler: %s',exc)
                fallback = True
            finally:
                cache.cache.clear()
                cache.inputs = None
        if result is None:
            if fallback:
                mm.soft_empty_cache()
            result = sampler.sample(model=model,**inputs)
        report = dict(preparations=cache.preparations if cache else 0,
                      paired=cache.paired if cache else 0,single=cache.single if cache else 0,
                      fallback=fallback,seconds=round(time.perf_counter()-started,2))
        logging.info('Asset Forge ACE sampling: %s',report)
        return {'ui':{'ace_sampling':[report]},'result':result}


class AceProjectedGuidance:
    """Project the guidance update in velocity space, per audio channel."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("MODEL",)}}

    RETURN_TYPES = ("MODEL",)
    FUNCTION = "patch"
    CATEGORY = "audio/assetforge"

    def patch(self, model):
        patched = model.clone()
        previous = None
        last_sigma = None

        def guide(args):
            nonlocal previous, last_sigma
            # Comfy supplies sigma * velocity, laid out [batch, channel, time].
            # ACE-Step projects along time and limits each channel separately.
            current = args["cond"]
            sigma = args["sigma"].reshape(-1, 1, 1)
            if args["cond_scale"] == 1 or torch.any(sigma <= 0):
                previous = last_sigma = None
                return current
            delta = (current - args["uncond"]) / sigma
            # A cached model can serve several songs. Euler starts at sigma 1.
            if previous is not None and previous.shape == delta.shape and torch.all(sigma < last_sigma):
                delta = delta - 0.75 * previous
            previous, last_sigma = delta, sigma
            length = torch.linalg.vector_norm(delta, dim=-1, keepdim=True)
            limited = delta * (2.5 / length.clamp_min(2.5))
            direction = torch.nn.functional.normalize(current, dim=-1)
            parallel = (limited * direction).sum(dim=-1, keepdim=True) * direction
            return current + sigma * (args["cond_scale"] - 1) * (limited - parallel)

        patched.set_model_sampler_cfg_function(guide)
        return (patched,)


def phrase_similarity(x):
    """Weakest of two consecutive matches, for three adjacent 4.2–32 s phrases."""
    best = 0.
    for lag in range(21,min(160,len(x)//3)+1):
        # Each row contains one phrase. Center each coordinate to ignore
        # a consistent instrumental colour shared by different melodies.
        windows = np.lib.stride_tricks.sliding_window_view(x,lag,axis=0)
        step = max(1,lag//8)
        starts = np.arange(0,len(x)-3*lag+1,step)
        a,b,c = (windows[starts+offset] for offset in (0,lag,2*lag))
        for block in (a,b,c):
            block -= block.mean(axis=2,keepdims=True)
        def dot(u,v):
            return np.einsum('ijk,ijk->i',u,v)
        energy = dot(b,b)
        first = 2*dot(a,b)/np.maximum(dot(a,a)+energy,1e-9)
        second = 2*dot(b,c)/np.maximum(dot(c,c)+energy,1e-9)
        best = max(best,float(np.minimum(first,second).max()))
    return round(100*best,1)


def plan_repetition(conditioning, check_phrases=False):
    """Look for short loops sustained locally, including nearly identical codes."""
    codes = np.asarray(conditioning[0][1]["audio_codes"][0], dtype=np.int64)
    sequences = list(zip(codes, codes[1:], codes[2:], codes[3:]))
    duplicate = 100*(1-len(set(sequences))/len(sequences)) if sequences else 0
    if len(codes) < 60:
        return round(duplicate, 2), 0.0, None
    # ACE 1.5's six FSQ coordinates. The scalar token IDs themselves have
    # no distance meaning. Compare only within a 12 s window at 5 codes/s.
    levels = np.array([8, 8, 8, 5, 5, 5])
    basis = np.cumprod([1, *levels[:-1]])
    x = ((codes[:, None] // basis) % levels) / (levels - 1)
    phrases = phrase_similarity(x) if check_phrases else None
    windows = np.lib.stride_tricks.sliding_window_view(x, 60, axis=0)[::10]
    centered = windows - windows.mean(axis=-1, keepdims=True)
    # A frozen 12 s block has no variance, so correlation alone misses it.
    if np.any(np.max(np.abs(centered), axis=(1, 2)) < 1e-8):
        return round(duplicate, 2), 100.0, phrases
    peak = 0.0
    # At least three cycles. A chorus returning minutes later is not a loop.
    for lag in range(2, 21):
        a, b = centered[:, :, :-lag], centered[:, :, lag:]
        energy = np.einsum('ijk,ijk->i', a, a) + np.einsum('ijk,ijk->i', b, b)
        similarity = 2*np.einsum('ijk,ijk->i', a, b) / np.maximum(energy, 1e-9)
        peak = max(peak, float(similarity.max()))
    return round(duplicate, 2), round(100*peak, 1), phrases


def repetition_risk(measures):
    duplicate, local, phrases = measures
    return max(duplicate / 10, local / 82, (phrases or 0) / 65)


class AcePlanChoice:
    """Try a second plan only when the first one is unusually repetitive."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"primary": ("CONDITIONING",),
                             "alternative": ("CONDITIONING", {"lazy": True})},
                "optional": {"check_phrases": ("BOOLEAN", {"default": False})}}

    RETURN_TYPES = ("CONDITIONING",)
    FUNCTION = "choose"
    CATEGORY = "audio/assetforge"

    def check_lazy_status(self, primary, alternative=None, check_phrases=False):
        if alternative is None and repetition_risk(plan_repetition(primary,check_phrases)) >= 1:
            return ["alternative"]
        return []

    def choose(self, primary, alternative=None, check_phrases=False):
        first = plan_repetition(primary,check_phrases)
        second = plan_repetition(alternative,check_phrases) if alternative is not None else None
        use_second = second is not None and repetition_risk(second) < repetition_risk(first)
        report = dict(primary_pct=first[0], primary_local=first[1], used_alternative=use_second,
                      alternative_pct=second[0] if second else None,
                      alternative_local=second[1] if second else None)
        if check_phrases:
            report.update(primary_phrase=first[2],alternative_phrase=second[2] if second else None)
        return {"ui": {"plan_check": [report]}, "result": (alternative if use_second else primary,)}


NODE_CLASS_MAPPINGS = {"AssetForgeAceSampler": AceCachedSampler,
                       "AssetForgeAceAPG": AceProjectedGuidance, "AssetForgeAcePlan": AcePlanChoice,
                       "AssetForgeAceOpening": AceOpening, "AssetForgeAceContinue": AceContinue,
                       "AssetForgeAceReference": AceReferenceAudio, "AssetForgeAceTimbre": AceReferenceTimbre}
