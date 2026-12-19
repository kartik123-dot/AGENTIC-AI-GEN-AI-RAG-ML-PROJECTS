
import streamlit as st
import os
import joblib
import sys
import sklearn
import numpy

st.write("Python:", sys.version)
st.write("Scikit-learn:", sklearn.__version__)
st.write("NumPy:", numpy.__version__)
st.write("Joblib:", joblib.__version__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model.pkl")

st.write("Model exists:", os.path.exists(MODEL_PATH))

try:
    bundle = joblib.load(MODEL_PATH)
    st.success("Model loaded successfully!")

except Exception as e:
    st.exception(e)
    st.stop()
