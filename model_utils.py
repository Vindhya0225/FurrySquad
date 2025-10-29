import tensorflow as tf
import numpy as np
from tensorflow.keras.preprocessing import image
import json
import os

MODEL_PATH = os.path.join(os.getcwd(), 'model', 'animal_species_model.h5')
CLASS_PATH = os.path.join(os.getcwd(), 'model', 'class_indices.json')

# Load model
model = tf.keras.models.load_model(MODEL_PATH)

# Load class indices
with open(CLASS_PATH) as f:
    class_indices = json.load(f)
labels = {v: k for k, v in class_indices.items()}

def predict_animal(img_path):
    img = image.load_img(img_path, target_size=(150,150))
    img_array = image.img_to_array(img)/255.0
    img_array = np.expand_dims(img_array, axis=0)
    pred = model.predict(img_array)
    return labels[np.argmax(pred)]
