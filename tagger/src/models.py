from __future__ import annotations

import contextlib
import csv
import os
from dataclasses import dataclass

import numpy as np
import timm
from timm.data.config import resolve_data_config
from timm.data.transforms_factory import create_transform
import torch
from huggingface_hub import hf_hub_download, snapshot_download
from PIL import Image

from .joytag_models import VisionModel

Image.MAX_IMAGE_PIXELS = None


@dataclass(frozen=True)
class TagScore:
    tag_name: str
    score: float
    category: str = "general"


@dataclass(frozen=True)
class ModelPrediction:
    model_name: str
    model_version: str
    scores: tuple[TagScore, ...]
    success: bool = True
    error: str | None = None


class BaseModelRunner:
    def __init__(self, name: str, version: str = "reference") -> None:
        self.name = name
        self.version = version

    def run(self, image_path: str) -> ModelPrediction:
        raise NotImplementedError("Model runners must implement run().")


class Eva02Runner(BaseModelRunner):
    def __init__(self) -> None:
        repo = os.getenv("TAGGER_EVA_MODEL", "wd-eva02-large-tagger-v3")
        super().__init__("eva-02", repo)
        self.repo = repo
        self.device = torch.device("cuda" if torch.cuda.is_available() and os.getenv("TAGGER_DEVICE", "cuda") != "cpu" else "cpu")
        self.model = None
        self.transform = None
        self.names: tuple[str, ...] = ()
        self.categories: tuple[str, ...] = ()

    def _load(self) -> None:
        if self.model is not None:
            return
        self.model = timm.create_model("hf_hub:" + f"SmilingWolf/{self.repo}").eval()
        self.model.load_state_dict(timm.models.load_state_dict_from_hf(f"SmilingWolf/{self.repo}"))
        self.model.to(self.device)
        if self.device.type == "cuda":
            self.model.half()
        cfg = resolve_data_config(self.model.pretrained_cfg, model=self.model)
        self.transform = create_transform(**cfg)
        with open(hf_hub_download(f"SmilingWolf/{self.repo}", "selected_tags.csv"), newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.names = tuple(row["name"] for row in rows)
        self.categories = tuple(self._category(int(row["category"]), str(row["name"])) for row in rows)

    @staticmethod
    def _category(category_id: int, name: str) -> str:
        if category_id == 4:
            return "character"
        if category_id == 9 or name.lower().startswith("rating:"):
            return "rating"
        return "general"

    def run(self, image_path: str) -> ModelPrediction:
        try:
            self._load()
            with Image.open(image_path) as source:
                source.load()
                if source.mode in ("RGBA", "LA", "P"):
                    rgba = source.convert("RGBA")
                    canvas = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                    canvas.alpha_composite(rgba)
                    image = canvas.convert("RGB")
                else:
                    image = source.convert("RGB")
                width, height = image.size
                side = max(width, height)
                square = Image.new("RGB", (side, side), (255, 255, 255))
                square.paste(image, ((side - width) // 2, (side - height) // 2))
            tensor = self.transform(square)
            tensor = tensor[[2, 1, 0]]
            tensor = tensor.to(self.device)
            if self.device.type == "cuda":
                tensor = tensor.half()
            with torch.inference_mode():
                logits = self.model(tensor.unsqueeze(0))
            probabilities = torch.sigmoid(logits.float()).cpu().numpy()[0]
            scores = tuple(
                TagScore(name, float(probabilities[index]), self.categories[index])
                for index, name in sorted(enumerate(self.names), key=lambda item: float(probabilities[item[0]]), reverse=True)
            )
            return ModelPrediction(self.name, self.version, scores)
        except Exception as exc:
            return ModelPrediction(self.name, self.version, (), success=False, error=str(exc))


class JoyTagRunner(BaseModelRunner):
    def __init__(self) -> None:
        repo = os.getenv("TAGGER_JOYTAG_MODEL", "fancyfeast/joytag")
        super().__init__("joytag", repo)
        self.repo = repo
        self.device = torch.device("cuda" if torch.cuda.is_available() and os.getenv("TAGGER_DEVICE", "cuda") != "cpu" else "cpu")
        self.model = None
        self.transform = None
        self.names: tuple[str, ...] = ()

    def _load(self) -> None:
        if self.model is not None:
            return
        import torchvision.transforms as transforms

        model_path = snapshot_download(self.repo)
        sdp_kernel = getattr(torch.backends.cuda, "sdp_kernel", None)
        if sdp_kernel is not None:
            torch.backends.cuda.sdp_kernel = lambda *args, **kwargs: contextlib.nullcontext()
        self.model = VisionModel.load_model(model_path, device=str(self.device)).eval().to(self.device)
        size = self.model.image_size
        self.transform = transforms.Compose([
            transforms.Resize((size, size), interpolation=transforms.InterpolationMode.BICUBIC),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.48145466, 0.4578275, 0.40821073], std=[0.26862954, 0.26130258, 0.27577711]),
        ])
        with open(os.path.join(model_path, "top_tags.txt"), encoding="utf-8") as handle:
            self.names = tuple(line.strip() for line in handle if line.strip())

    def run(self, image_path: str) -> ModelPrediction:
        try:
            self._load()
            with Image.open(image_path) as source:
                source.load()
                if source.mode in ("RGBA", "LA", "P"):
                    rgba = source.convert("RGBA")
                    background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                    background.alpha_composite(rgba)
                    image = background.convert("RGB")
                else:
                    image = source.convert("RGB")
            tensor = self.transform(image).to(self.device)
            with torch.inference_mode(), torch.autocast(self.device.type, dtype=torch.float16, enabled=self.device.type == "cuda"):
                logits = self.model({"image": tensor.unsqueeze(0)})["tags"]
            probabilities = torch.sigmoid(logits.float()).cpu().numpy()[0]
            scores = tuple(
                TagScore(name, float(probabilities[index]), "general")
                for index, name in sorted(enumerate(self.names), key=lambda item: float(probabilities[item[0]]), reverse=True)
            )
            return ModelPrediction(self.name, self.version, scores)
        except Exception as exc:
            return ModelPrediction(self.name, self.version, (), success=False, error=str(exc))


def get_model_runners(model_names: tuple[str, ...] | None = None) -> tuple[BaseModelRunner, ...]:
    selected = set(model_names or ("eva-02", "joytag"))
    runners: list[BaseModelRunner] = []
    if "eva-02" in selected:
        runners.append(Eva02Runner())
    if "joytag" in selected:
        runners.append(JoyTagRunner())
    unknown = selected - {"eva-02", "joytag"}
    if unknown:
        raise ValueError(f"Unsupported tagger model name(s): {', '.join(sorted(unknown))}")
    return tuple(runners)
