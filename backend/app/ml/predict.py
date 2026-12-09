import json
import math
import threading
import zipfile
from pathlib import PurePosixPath
from pathlib import Path
from typing import Any

from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[3]
ML_DIR = PROJECT_ROOT / "ml"
MODEL_PATH = ML_DIR / "model.keras"
CLASS_NAMES_PATH = ML_DIR / "class_names.json"
RECOMMENDATIONS_PATH = ML_DIR / "recommendations.json"
THRESHOLD_PATH = ML_DIR / "confidence_threshold.json"
DEFAULT_IMAGE_SIZE = 224
MAX_MODEL_BYTES = 512 * 1024 * 1024
MAX_MODEL_UNCOMPRESSED_BYTES = 1024 * 1024 * 1024


class PredictionError(Exception):
    """Raised when model assets cannot safely produce a valid result."""


_model_lock = threading.Lock()
_cached_model: Any | None = None
_cached_mtime: int | None = None
_cached_classes: list[str] | None = None
_cached_recommendations: dict[str, Any] | None = None
_cached_threshold: float | None = None
_startup_error: str | None = None
_model_missing = False


def _read_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as source:
            return json.load(source)
    except (OSError, json.JSONDecodeError) as exc:
        raise PredictionError(f"Could not read {path.name}. Check the model files in the ml folder.") from exc


def _crop_prefixes(crop: str) -> set[str]:
    return {
        "tomato": {"tomato"},
        "potato": {"potato"},
        "maize": {"maize", "corn", "corn_(maize)"},
    }[crop.lower()]


def _class_crop(class_name: str) -> str | None:
    prefix = class_name.split("___", maxsplit=1)[0].strip().lower()
    if prefix == "corn_(maize)" or prefix == "corn":
        return "maize"
    return prefix if prefix in {"tomato", "potato", "maize"} else None


def _belongs_to_crop(class_name: str, crop: str) -> bool:
    return _class_crop(class_name) == crop.lower()


def _normalize_class_key(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


def _recommendation_for(
    label: str,
    recommendations: dict[str, Any],
) -> tuple[str, list[str]]:
    model_crop, separator, model_suffix = label.partition("___")
    crop = "maize" if model_crop.lower() in {"corn", "corn_(maize)"} else model_crop.lower()
    wanted = _normalize_class_key(f"{crop}___{model_suffix}")
    matched = next(
        (
            entry
            for key, entry in recommendations.items()
            if isinstance(entry, dict) and _normalize_class_key(key) == wanted
        ),
        None,
    ) if separator else None

    # The supplied recommendation bundle uses a short spider-mite key while
    # the model's ordered class name contains the full PlantVillage class.
    if matched is None and crop == "tomato" and _normalize_class_key(model_suffix).startswith("spidermites"):
        matched = recommendations.get("Tomato___Spider_mites")

    if not isinstance(matched, dict):
        return (
            "The model did not find crop-care guidance for this class.",
            ["Treat this as uncertain and ask a local agriculture extension officer to confirm symptoms."],
        )
    summary = matched.get("summary")
    actions = matched.get("actions")
    if not isinstance(summary, str) or not summary.strip():
        summary = "General crop-care guidance is not available for this class."
    if not isinstance(actions, list):
        actions = []
    clean_actions = [item.strip()[:500] for item in actions if isinstance(item, str) and item.strip()][:6]
    return summary[:1000], clean_actions


def _load_classes_and_recommendations() -> tuple[list[str], dict[str, Any], float]:
    classes = _read_json(CLASS_NAMES_PATH)
    recommendations = _read_json(RECOMMENDATIONS_PATH)
    threshold_config = _read_json(THRESHOLD_PATH) if THRESHOLD_PATH.exists() else {"threshold": 0.7}
    if (
        not isinstance(classes, list)
        or not classes
        or len(classes) > 1000
        or not all(isinstance(name, str) and 1 <= len(name) <= 120 for name in classes)
        or len({_normalize_class_key(name) for name in classes}) != len(classes)
    ):
        raise PredictionError("class_names.json must contain unique, ordered class-name strings.")
    if any(_class_crop(name) is None or "___" not in name for name in classes):
        raise PredictionError("Each model class must start with Tomato___, Potato___, or Maize___.")
    if not isinstance(recommendations, dict) or len(recommendations) > 2000:
        raise PredictionError("recommendations.json must contain an object keyed by model class.")
    if not isinstance(threshold_config, dict):
        raise PredictionError("confidence_threshold.json must contain a threshold object.")
    try:
        threshold = float(threshold_config.get("threshold", 0.7))
    except (TypeError, ValueError) as exc:
        raise PredictionError("The model confidence threshold must be a number from 0 to 1.") from exc
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise PredictionError("The model confidence threshold must be a number from 0 to 1.")
    return classes, recommendations, threshold


def _validate_model(model: Any, classes: list[str]) -> tuple[int, int]:
    input_shape = model.input_shape
    output_shape = model.output_shape
    if isinstance(input_shape, list) or not isinstance(input_shape, tuple) or len(input_shape) != 4:
        raise PredictionError("The model must accept one RGB image input shaped [batch, height, width, 3].")
    if input_shape[-1] != 3:
        raise PredictionError("The model input must have exactly 3 RGB channels.")
    height = int(input_shape[1] or DEFAULT_IMAGE_SIZE)
    width = int(input_shape[2] or DEFAULT_IMAGE_SIZE)
    if not 1 <= height <= 4096 or not 1 <= width <= 4096:
        raise PredictionError("The model input image dimensions are invalid.")
    if isinstance(output_shape, list) or not isinstance(output_shape, tuple) or len(output_shape) != 2:
        raise PredictionError("The model must return one class-score vector per image.")
    output_count = output_shape[-1]
    if output_count is None or int(output_count) != len(classes):
        raise PredictionError("The model output count does not match class_names.json.")
    return width, height


def _validate_model_archive() -> None:
    try:
        with zipfile.ZipFile(MODEL_PATH) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            if len(entries) > 256:
                raise PredictionError("model.keras contains too many archive entries.")
            if not {"config.json", "metadata.json", "model.weights.h5"}.issubset(names):
                raise PredictionError("model.keras is missing its model configuration or weights.")
            if sum(entry.file_size for entry in entries) > MAX_MODEL_UNCOMPRESSED_BYTES:
                raise PredictionError("model.keras expands beyond the 1 GB safety limit.")
            for entry in entries:
                path = PurePosixPath(entry.filename)
                if path.is_absolute() or ".." in path.parts or "\\" in entry.filename:
                    raise PredictionError("model.keras contains an unsafe archive path.")
            config_info = archive.getinfo("config.json")
            if config_info.file_size > 16 * 1024 * 1024:
                raise PredictionError("model.keras configuration is too large to validate safely.")
            config = json.loads(archive.read(config_info))
            if not isinstance(config, dict) or config.get("class_name") not in {"Functional", "Sequential"}:
                raise PredictionError("model.keras must contain a supported Keras Sequential or Functional model.")
    except PredictionError:
        raise
    except (OSError, zipfile.BadZipFile, KeyError, json.JSONDecodeError) as exc:
        raise PredictionError("model.keras is not a valid zipped Keras model file.") from exc


def initialize_model() -> None:
    """Load and validate the configured model once during API startup."""
    global _cached_model, _cached_mtime, _cached_classes
    global _cached_recommendations, _cached_threshold, _startup_error, _model_missing

    with _model_lock:
        if not MODEL_PATH.exists():
            _model_missing = True
            _startup_error = None
            return
        _model_missing = False
        try:
            if not MODEL_PATH.is_file() or MODEL_PATH.stat().st_size > MAX_MODEL_BYTES:
                raise PredictionError("model.keras is missing, not a file, or larger than the 512 MB limit.")
            _validate_model_archive()
            classes, recommendations, threshold = _load_classes_and_recommendations()
            import tensorflow as tf

            model = tf.keras.models.load_model(MODEL_PATH, compile=False, safe_mode=True)
            _validate_model(model, classes)
            _cached_model = model
            _cached_mtime = MODEL_PATH.stat().st_mtime_ns
            _cached_classes = classes
            _cached_recommendations = recommendations
            _cached_threshold = threshold
            _startup_error = None
        except PredictionError as exc:
            _startup_error = str(exc)
            _cached_model = None
        except ImportError:
            _startup_error = (
                "The trained model is present, but TensorFlow is not installed. "
                "Install it with: pip install -r backend\\requirements-ml.txt"
            )
            _cached_model = None
        except Exception as exc:
            # Keep model internals and filesystem details out of user-facing errors.
            _startup_error = f"Could not load model.keras safely ({type(exc).__name__}). Check the model bundle and runtime version."
            _cached_model = None


def model_status() -> str:
    if _model_missing:
        return "demo"
    return "ready" if _cached_model is not None else "unavailable"


def _softmax(values: list[float]) -> list[float]:
    maximum = max(values)
    exponentials = [math.exp(value - maximum) for value in values]
    denominator = sum(exponentials)
    return [value / denominator for value in exponentials]


def _model_predict(image_path: Path, crop: str) -> dict[str, Any]:
    model = _cached_model
    classes = _cached_classes
    recommendations = _cached_recommendations
    threshold = _cached_threshold
    if model is None or classes is None or recommendations is None or threshold is None:
        raise PredictionError(_startup_error or "The trained model is not ready. Check the model files and restart the API.")

    import numpy as np

    width, height = _validate_model(model, classes)
    eligible = [index for index, name in enumerate(classes) if _belongs_to_crop(name, crop)]
    if not eligible:
        raise PredictionError(f"No classes for {crop} are listed in class_names.json.")
    try:
        with Image.open(image_path) as image:
            # Match tf.keras.utils.load_img's default interpolation used by
            # the supplied inference script.
            rgb = image.convert("RGB").resize((width, height), Image.Resampling.NEAREST)
            # The supplied model contains a Rescaling(scale=1/127.5, offset=-1)
            # layer. Pass RGB pixels in 0..255, matching the bundle's predict script.
            batch = np.asarray(rgb, dtype=np.float32)[None, ...]
        raw_output = np.asarray(model.predict(batch, verbose=0), dtype=np.float64)
    except PredictionError:
        raise
    except Exception as exc:
        raise PredictionError("The trained model could not analyze this image.") from exc

    if raw_output.ndim != 2 or raw_output.shape[0] != 1 or raw_output.shape[1] != len(classes):
        raise PredictionError("The model output does not match the configured class list.")
    scores = raw_output[0].tolist()
    if not all(math.isfinite(score) for score in scores):
        raise PredictionError("The model returned an invalid score. Check the trained model.")
    total = sum(scores)
    if min(scores) < 0 or max(scores) > 1 or not math.isclose(total, 1.0, rel_tol=0, abs_tol=0.02):
        scores = _softmax(scores)
    else:
        scores = [score / total for score in scores]

    selected_index = max(eligible, key=lambda index: scores[index])
    label = classes[selected_index]
    score = scores[selected_index]
    recommendation, actions = _recommendation_for(label, recommendations)
    confident = score >= threshold
    if confident:
        explanation = (
            f"The model's top class score is {score:.0%}, at or above the configured "
            f"{threshold:.0%} review threshold. This is not a diagnosis; confirm treatment decisions locally."
        )
    else:
        explanation = (
            f"Uncertain result: the model score ({score:.0%}) is below the configured "
            f"{threshold:.0%} review threshold. Use the advice as general guidance and confirm symptoms locally."
        )
    return {
        "prediction_mode": "model",
        "predicted_label": label,
        "confidence": score,
        "is_confident": confident,
        "recommendation": recommendation,
        "recommendation_actions": actions,
        "explanation": explanation,
    }


def _demo_predict(image_path: Path, crop: str) -> dict[str, Any]:
    with Image.open(image_path) as source:
        image = source.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
        pixels = list(image.getdata())

    green = yellow = brown = 0
    for red, green_value, blue in pixels:
        if green_value > red * 1.05 and green_value > blue * 1.04 and green_value > 45:
            green += 1
        if red > 95 and green_value > 85 and blue < 145 and abs(red - green_value) < 75:
            yellow += 1
        if red > green_value * 1.12 and green_value > blue * 1.08 and red < 190:
            brown += 1

    total = max(len(pixels), 1)
    green_ratio, yellow_ratio, brown_ratio = green / total, yellow / total, brown / total
    crop_classes = {
        "tomato": ("Tomato___Healthy", "Tomato___Early_blight", "Tomato___Leaf_Mold", "Tomato___Bacterial_spot"),
        "potato": ("Potato___Healthy", "Potato___Early_blight", "Potato___Late_blight", "Potato___Late_blight"),
        "maize": ("Maize___Healthy", "Maize___Northern_Leaf_Blight", "Maize___Cercospora_leaf_spot_Gray_leaf_spot", "Maize___Common_rust"),
    }
    healthy, brown_class, yellow_class, other_class = crop_classes[crop.lower()]
    if green_ratio >= 0.52 and brown_ratio < 0.045 and yellow_ratio < 0.18:
        label, signal = healthy, green_ratio
    elif brown_ratio >= yellow_ratio and brown_ratio >= 0.04:
        label, signal = brown_class, brown_ratio
    elif yellow_ratio >= 0.08:
        label, signal = yellow_class, yellow_ratio
    else:
        label, signal = other_class, max(yellow_ratio, brown_ratio, 0.04)

    summary, actions = _recommendation_for(label, _read_json(RECOMMENDATIONS_PATH))
    illustrative_score = min(0.78, max(0.53, 0.53 + signal * 0.45))
    return {
        "prediction_mode": "demo",
        "predicted_label": label,
        "confidence": illustrative_score,
        "is_confident": False,
        "recommendation": summary,
        "recommendation_actions": actions,
        "explanation": "Demo estimate only: this mode uses broad color patterns, not a trained disease model. The displayed score is illustrative, not calibrated confidence. Do not use it to decide treatment.",
    }


def predict(image_path: str | Path, crop: str) -> dict[str, Any]:
    """Return a validated trained-model result, or the clearly labeled demo fallback."""
    if crop.lower() not in {"tomato", "potato", "maize"}:
        raise PredictionError("Choose Tomato, Potato, or Maize.")
    path = Path(image_path)
    if not path.is_file():
        raise PredictionError("The uploaded image is not available for analysis.")
    if MODEL_PATH.exists():
        if _cached_model is None and not _startup_error:
            initialize_model()
        return _model_predict(path, crop)
    return _demo_predict(path, crop)
