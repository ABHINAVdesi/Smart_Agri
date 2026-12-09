# Model integration

## Model in this project

The supplied bundle is installed here: `model.keras`, `class_names.json`, `recommendations.json`, and `confidence_threshold.json`. The API loads the model once during startup and uses safe Keras deserialization. If loading fails, the API still starts, but analysis is reported as unavailable instead of silently falling back to the demo. Restart the API after changing model files.

The bundle has 17 output classes: 4 maize, 3 potato, and 10 tomato classes. The model accepts a 224 × 224 RGB image in the 0–255 range and includes its own Rescaling layer to convert inputs to −1..1. The adapter matches the supplied `predict_image.py` preprocessing but does not execute that script. The model outputs a softmax vector; scores below the supplied 0.70 threshold are labeled uncertain. Tomato spider-mite and maize `Corn_(maize)` class names are mapped to the matching recommendation entries.

## Demo mode

With no `model.keras` in this folder, the app uses a simple color-pattern demo estimate. It is clearly marked as a demo and must not be used to make treatment decisions. Its score is illustrative, not a calibrated model confidence.

## Install a trained Keras model

Copy `model.keras` into this folder and keep `class_names.json` in the exact output order used during training. Each class name should begin with `Tomato___`, `Potato___`, or `Maize___`. Add a matching key for every class to `recommendations.json`.

For a replacement model, use one RGB image input, a single class-score output vector, and keep `class_names.json` in the exact output order used during training. The adapter reads fixed dimensions from the model and passes pixel values in the range expected by the model's own preprocessing layer. If a replacement model expects different scaling, update `backend/app/ml/predict.py` to match it before using the model.

Install the optional inference dependency from the project folder:

```powershell
pip install -r backend\requirements-ml.txt
```

The app loads the Keras file with `safe_mode=True` and without compiling it. Install the runtime once from the project folder with `pip install -r backend\requirements-ml.txt`. This downloads TensorFlow, so internet access is required for first-time setup. On native Windows, TensorFlow runs on CPU; NVIDIA GPU inference requires WSL2. See the [official TensorFlow installation guide](https://www.tensorflow.org/install/pip).
