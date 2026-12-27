"""Asset Forge's local ComfyUI node for ACE-Step 1.5 XL SFT."""
import torch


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


def repeated_codes(conditioning):
    # ACE's planner emits 5 codes/s. Count exact repeated 0.8s sequences.
    codes = conditioning[0][1]["audio_codes"][0]
    sequences = list(zip(codes, codes[1:], codes[2:], codes[3:]))
    if not sequences:
        return 0.0
    return round(100*(1-len(set(sequences))/len(sequences)), 2)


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
        if alternative is None and repeated_codes(primary) >= 10:
            return ["alternative"]
        return []

    def choose(self, primary, alternative=None):
        first = repeated_codes(primary)
        second = repeated_codes(alternative) if alternative is not None else None
        use_second = second is not None and second < first
        report = dict(primary_pct=first, alternative_pct=second, used_alternative=use_second)
        return {"ui": {"plan_check": [report]}, "result": (alternative if use_second else primary,)}


NODE_CLASS_MAPPINGS = {"AssetForgeAceAPG": AceProjectedGuidance, "AssetForgeAcePlan": AcePlanChoice}
