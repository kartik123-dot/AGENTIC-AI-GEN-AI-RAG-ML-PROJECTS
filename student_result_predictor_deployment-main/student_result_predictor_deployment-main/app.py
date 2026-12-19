
import streamlit as st
import pandas as pd
import joblib
import os

# ---------- Page setup ----------
st.set_page_config(
    page_title="Student Result Predictor",
    page_icon="🎓",
    layout="centered"
)

st.title("🎓 Student Result Predictor")

st.write(
    "This tool predicts whether a student is likely to **Pass** or **Fail** "
    "based on study habits and background information."
)

# ---------- Model path ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model.pkl")


# ---------- Load model ----------
@st.cache_resource
def load_model():
    if not os.path.exists(MODEL_PATH):
        st.error(f"Model file not found: {MODEL_PATH}")
        st.stop()

    return joblib.load(MODEL_PATH)


try:
    bundle = load_model()

    model = bundle["model"]
    encoders = bundle["encoders"]
    columns = bundle["columns"]

except Exception as e:
    st.error(f"Error loading model: {e}")
    st.stop()


# ---------- Input form ----------
st.subheader("Enter Student Details")

col1, col2 = st.columns(2)

inputs = {}

field_config = {
    "study_hours": {
        "label": "Study Hours Per Week",
        "min": 0.0,
        "max": 40.0,
        "default": 10.0
    },

    "attendance_pct": {
        "label": "Attendance (%)",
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
        "label": "Participates in Extracurricular Activities?"
    },

    "internet_access": {
        "label": "Has Internet Access at Home?"
    }
}


# ---------- Generate input fields ----------
for i, col in enumerate(columns):

    target_col = col1 if i % 2 == 0 else col2

    cfg = field_config.get(col, {})
    label = cfg.get("label", col)

    if col in encoders:

        options = list(encoders[col].classes_)

        inputs[col] = target_col.selectbox(
            label,
            options=options,
            key=col
        )

    else:

        inputs[col] = target_col.number_input(
            label,
            min_value=float(cfg.get("min", 0.0)),
            max_value=float(cfg.get("max", 100.0)),
            value=float(cfg.get("default", 0.0)),
            key=col
        )


st.divider()


# ---------- Prediction ----------
if st.button(
    "🔮 Predict Result",
    type="primary",
    use_container_width=True
):

    try:
        row = {}

        for col in columns:

            if col in encoders:

                row[col] = encoders[col].transform(
                    [inputs[col]]
                )[0]

            else:

                row[col] = inputs[col]

        # Create DataFrame
        input_df = pd.DataFrame([row], columns=columns)

        # Prediction
        prediction = model.predict(input_df)[0]

        # Prediction probability
        probabilities = model.predict_proba(input_df)[0]

        confidence = max(probabilities) * 100

        # Display result
        st.subheader("Prediction Result")

        if prediction == "Pass":

            st.success(f"✅ Prediction: {prediction}")

        else:

            st.error(f"❌ Prediction: {prediction}")

        st.metric(
            label="Prediction Confidence",
            value=f"{confidence:.2f}%"
        )

        st.progress(float(confidence / 100))

        # Details
        with st.expander("See Prediction Details"):

            st.write("Student Input Details")

            st.dataframe(
                pd.DataFrame([inputs]),
                use_container_width=True
            )

            st.write("Class Probabilities")

            probability_df = pd.DataFrame({
                "Result": model.classes_,
                "Probability (%)": probabilities * 100
            })

            st.dataframe(
                probability_df,
                use_container_width=True
            )

    except Exception as e:

        st.error(f"Prediction Error: {e}")


st.divider()

st.caption(
    "Built with a Random Forest model · "
    "For educational demonstration purposes only."
)
