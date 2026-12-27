"""Asset Forge's local ComfyUI nodes for ACE-Step 1.5."""
import re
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
                                                  "mix_tags": ("STRING", {"default": ""})}}

    RETURN_TYPES = ("CONDITIONING",)
    FUNCTION = "encode"
    CATEGORY = "audio/assetforge"

    def encode(self, clip, tags, timesignature, opening=None, mix_tags="", **settings):
        options = dict(settings, timesignature=int(timesignature), generate_audio_codes=True)
        tokens = clip.tokenize(tags, **options)
        if mix_tags:
            # Only the diffusion model sees the mix instruction. Keep LM prompts,
            # lyric tokens, duration and both planning seeds exactly as before.
            tokens["qwen3_06b"] = clip.tokenize(mix_tags, **options)["qwen3_06b"]
        if opening is None:
            return (clip.encode_from_tokens_scheduled(tokens),)

        from inspect import signature
        from comfy.text_encoders.ace15 import sample_manual_loop_no_classes

        # The ACE tokenizer exposes relative audio codes. The LM prompt uses vocabulary IDs.
        params = signature(sample_manual_loop_no_classes).parameters
        start = params["audio_start_id"].default
        end = params["audio_end_id"].default
        if not opening or not all(0 <= code < end-start for code in opening):
            raise ValueError("잘못된 ACE-Step 도입부 코드입니다.")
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


def plan_repetition(conditioning):
    """Look for short loops sustained locally, including nearly identical codes."""
    codes = np.asarray(conditioning[0][1]["audio_codes"][0], dtype=np.int64)
    sequences = list(zip(codes, codes[1:], codes[2:], codes[3:]))
    duplicate = 100*(1-len(set(sequences))/len(sequences)) if sequences else 0
    if len(codes) < 60:
        return round(duplicate, 2), 0.0
    # ACE 1.5's six FSQ coordinates. The scalar token IDs themselves have
    # no distance meaning. Compare only within a 12 s window at 5 codes/s.
    levels = np.array([8, 8, 8, 5, 5, 5])
    basis = np.cumprod([1, *levels[:-1]])
    x = ((codes[:, None] // basis) % levels) / (levels - 1)
    windows = np.lib.stride_tricks.sliding_window_view(x, 60, axis=0)[::10]
    centered = windows - windows.mean(axis=-1, keepdims=True)
    # A frozen 12 s block has no variance, so correlation alone misses it.
    if np.any(np.max(np.abs(centered), axis=(1, 2)) < 1e-8):
        return round(duplicate, 2), 100.0
    peak = 0.0
    # At least three cycles. A chorus returning minutes later is not a loop.
    for lag in range(2, 21):
        a, b = centered[:, :, :-lag], centered[:, :, lag:]
        energy = np.einsum('ijk,ijk->i', a, a) + np.einsum('ijk,ijk->i', b, b)
        similarity = 2*np.einsum('ijk,ijk->i', a, b) / np.maximum(energy, 1e-9)
        peak = max(peak, float(similarity.max()))
    return round(duplicate, 2), round(100*peak, 1)


def repetition_risk(measures):
    duplicate, local = measures
    return max(duplicate / 10, local / 82)


class AcePlanChoice:
    """Try a second plan only when the first one is unusually repetitive."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"primary": ("CONDITIONING",),
                             "alternative": ("CONDITIONING", {"lazy": True})}}

    RETURN_TYPES = ("CONDITIONING",)
    FUNCTION = "choose"
    CATEGORY = "audio/assetforge"

    def check_lazy_status(self, primary, alternative=None):
        if alternative is None and repetition_risk(plan_repetition(primary)) >= 1:
            return ["alternative"]
        return []

    def choose(self, primary, alternative=None):
        first = plan_repetition(primary)
        second = plan_repetition(alternative) if alternative is not None else None
        use_second = second is not None and repetition_risk(second) < repetition_risk(first)
        report = dict(primary_pct=first[0], primary_local=first[1], used_alternative=use_second,
                      alternative_pct=second[0] if second else None,
                      alternative_local=second[1] if second else None)
        return {"ui": {"plan_check": [report]}, "result": (alternative if use_second else primary,)}


NODE_CLASS_MAPPINGS = {"AssetForgeAceAPG": AceProjectedGuidance, "AssetForgeAcePlan": AcePlanChoice,
                       "AssetForgeAceOpening": AceOpening, "AssetForgeAceContinue": AceContinue,
                       "AssetForgeAceReference": AceReferenceAudio, "AssetForgeAceTimbre": AceReferenceTimbre}
