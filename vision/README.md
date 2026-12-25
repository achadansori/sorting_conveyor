# Finding the screws with YOLOv8n

![Detections on two test pictures](detection_example.jpg)

*Two test pictures. Green boxes are correct, the red one is the reflection of a lamp that the model took for a screw.*

The model looks for the heads of the M4 screws in the picture of the conveyor camera. An item with fewer than four screws is NG.

> **All pictures come from the simulation**, so the results below say nothing about a real camera. The model is not used by the sorting program yet, which inspects the items with OpenCV ([inspector.py](../ros2_ws/src/openplc_control/openplc_control/inspector.py)).

| File | Contents |
|---|---|
| `make_dataset.py` | takes the pictures in Gazebo and writes their labels |
| `dataset/` | 150 pictures of 960 × 720 with 518 screws: 100 for training, 25 for validation, 25 for testing |
| `train_yolov8n.ipynb` | notebook for Google Colab |
| `detections.json`, `draw_detections.py` | boxes found on some test pictures, and the script that draws them |

The position of every screw in the simulation is known, so the labels were not drawn by hand. Light, colour of housing and screws, position of the item, blur and noise are random.

## Results

YOLOv8n, 80 epochs, 640 pixels, trained in 2 to 3 minutes on a Tesla T4. Tested on 25 pictures from a simulated world that was not used for training:

| Measure | Value |
|---|---|
| Precision | 0.999 |
| Recall | 0.990 |
| mAP50 | 0.999 |
| mAP50-95 | 0.943 |
| Correct number of screws | 23 of 25 pictures |

The two pictures with a wrong count:

- `test_5_007.jpg`: the white housing is over-exposed and one of the four screws is hardly visible.
- `test_5_012.jpg`: the reflection of a lamp on the belt counted as a screw. Its confidence was just under 0.6; real screws are mostly above 0.9.

The trained weights are not in this repository. The notebook makes them again in a few minutes.

## Training again

1. Open `train_yolov8n.ipynb` in Google Colab and choose the **T4 GPU** runtime.
2. Choose **Run all**. The notebook takes the dataset from this repository, unless you have uploaded your own `dataset_screw.zip`.
3. Download `/content/runs/screw/weights/best.pt`. Colab deletes its files when the runtime stops.

To make a new dataset, build the simulation first ([README](../README.md#running-the-simulation)) and run this in the main folder. It replaces `dataset/`, takes about half a minute and also writes `dataset_screw.zip` for the notebook:

```bash
source ros2_ws/install/setup.bash
python3 vision/make_dataset.py
```

`--pictures 50` sets the number of pictures per simulated world; there are six worlds.

A model trained with Ultralytics YOLOv8 falls under their licence, AGPL-3.0.
