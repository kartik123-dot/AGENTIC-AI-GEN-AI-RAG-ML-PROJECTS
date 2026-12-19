
import streamlit as st
import pandas as pd
import joblib
import os
import sys
import sklearn
import numpy as np

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Student Result Predictor",
    page_icon="🎓",
    layout="centered"
)

st.title("🎓 Student Result Predictor")

st.write(
    "Predict whether a student is likely to Pass or Fail "
    "based on study habits and background information."
)

# ==========================================
# ENVIRONMENT INFORMATION
# ==========================================

# Uncomment these lines if you want to check versions
# st.write("Python:", sys.version)
# st.write("Scikit-learn:", sklearn.__version__)
# st.write("NumPy:", np.__version__)
# st.write("Joblib:", joblib.__version__)

# ==========================================
# MODEL FILE PATH
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(BASE_DIR, "model.pkl")


# ==========================================
# LOAD MODEL
# ==========================================

@st.cache_resource
def load_model():

    if not os.path.isfile(MODEL_PATH):
        raise FileNotFoundError(
            f"model.pkl not found at: {MODEL_PATH}"
        )

    bundle = joblib.load(MODEL_PATH)

    required_keys = ["model", "encoders", "columns"]

    for key in required_keys:
        if key not in bundle:
            raise KeyError(
                f"Missing '{key}' in model bundle."
            )

    return bundle


try:

    bundle = load_model()

    model = bundle["model"]
    encoders = bundle["encoders"]
    columns = bundle["columns"]

except Exception as e:

    st.error("Unable to load the ML model.")

    st.exception(e)

    st.info(
        "If the error mentions Tree.__cinit__, "
        "check Scikit-learn compatibility or retrain the model."
    )

    st.stop()


# ==========================================
# INPUT FIELD CONFIGURATION
# ==========================================

st.subheader("📝 Enter Student Details")

field_config = {

    "study_hours": {
        "label": "Study Hours Per Week",
        "min": 0.0,
        "max": 40.0,
        "default": 10.0
    },

    "attendance_pct": {
        "label": "Attendance Percentage",
        "min": 0.0,
        "max": 100.0,
        "default": 75.0
    },

    "previous_score": {
        "label": "Previous Exam Score",
        "min": 0.0,
        "max": 100.0,
        "default": 60.0
    },

    "extra_curricular": {
        "label": "Extracurricular Activities"
    },

    "internet_access": {
        "label": "Internet Access at Home"
    }
}


# ==========================================
# CREATE INPUT FORM
# ==========================================

inputs = {}

with st.form("student_prediction_form"):

    col1, col2 = st.columns(2)

    for i, col in enumerate(columns):

        target_col = col1 if i % 2 == 0 else col2

        cfg = field_config.get(col, {})

        label = cfg.get("label", col)

        if col in encoders:

            options = list(encoders[col].classes_)

            inputs[col] = target_col.selectbox(
                label,
                options=options,
                key=f"input_{col}"
            )

        else:

            inputs[col] = target_col.number_input(
                label,
                min_value=float(cfg.get("min", 0.0)),
                max_value=float(cfg.get("max", 100.0)),
                value=float(cfg.get("default", 0.0)),
                key=f"input_{col}"
            )

    submit = st.form_submit_button(
        "🔮 Predict Result",
        type="primary",
        use_container_width=True
    )


# ==========================================
# PREDICTION
# ==========================================

if submit:

    try:

        row = {}

        for col in columns:

            if col in encoders:

                row[col] = encoders[col].transform(
                    [inputs[col]]
                )[0]

            else:

                row[col] = inputs[col]

        # Create input DataFrame
        input_df = pd.DataFrame(
            [row],
            columns=columns
        )

        # Predict result
        prediction = model.predict(input_df)[0]

        st.divider()

        st.subheader("🎯 Prediction Result")

        if prediction == "Pass":

            st.success(f"✅ Student Result: {prediction}")

        else:

            st.error(f"❌ Student Result: {prediction}")

        # Probability calculation
        if hasattr(model, "predict_proba"):

            probabilities = model.predict_proba(input_df)[0]

            confidence = float(np.max(probabilities)) * 100

            st.metric(
                "Prediction Confidence",
                f"{confidence:.2f}%"
            )

            st.progress(
                min(max(confidence / 100, 0.0), 1.0)
            )

            probability_df = pd.DataFrame({
                "Result": model.classes_,
                "Probability (%)": probabilities * 100
            })

            with st.expander("View Class Probabilities"):

                st.dataframe(
                    probability_df,
                    use_container_width=True
                )

        # Display input details
        with st.expander("View Student Details"):

            st.dataframe(
                pd.DataFrame([inputs]),
                use_container_width=True
            )

    except Exception as e:

        st.error("Prediction failed.")

        st.exception(e)


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "Built with Random Forest Machine Learning Model | "
    "For educational demonstration purposes only."
)
