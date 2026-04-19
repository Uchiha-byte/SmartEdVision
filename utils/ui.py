"""
UI Enhancement utils to inject premium styling into Streamlit.
"""
import streamlit as st

def inject_custom_css():
    """
    Injects global CSS into the Streamlit app to provide a premium, modern design.
    """
    custom_css = """
    <style>
        /* Import Google Fonts */
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');

        /* Apply Font Globally */
        html, body, [class*="css"] {
            font-family: 'Outfit', sans-serif !important;
        }

        /* Main Container Styling */
        .block-container {
            padding-top: 2rem !important;
            padding-bottom: 2rem !important;
        }

        /* Streamlit Header / Footer removing for clean look */
        header {
            visibility: hidden;
        }
        footer {
            visibility: hidden;
        }

        /* Buttons Styling with Floating Animations */
        .stButton > button {
            border-radius: 8px !important;
            font-weight: 600 !important;
            transition: all 0.3s ease !important;
            border: 1px solid rgba(150, 150, 150, 0.2) !important;
            background: linear-gradient(135deg, rgba(255, 255, 255, 0.05), rgba(255, 255, 255, 0));
            backdrop-filter: blur(10px);
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        }
        .stButton > button:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 8px 15px rgba(0, 0, 0, 0.15) !important;
            background: linear-gradient(135deg, rgba(100, 100, 255, 0.1), rgba(100, 200, 255, 0.1));
            border-color: rgba(100, 100, 255, 0.4) !important;
        }
        
        /* Primary Button */
        .stButton > button[kind="primary"] {
            background: #4A90E2 !important;
            background: linear-gradient(135deg, #4A90E2, #50E3C2) !important;
            color: white !important;
            border: none !important;
            box-shadow: 0 4px 10px rgba(74, 144, 226, 0.3) !important;
        }
        .stButton > button[kind="primary"]:hover {
            opacity: 0.9;
            box-shadow: 0 6px 15px rgba(74, 144, 226, 0.5) !important;
        }

        /* Input Fields */
        .stTextInput > div > div > input, .stNumberInput > div > div > input {
            border-radius: 8px !important;
            border: 1px solid rgba(150, 150, 150, 0.3) !important;
            transition: all 0.3s ease;
        }
        .stTextInput > div > div > input:focus, .stNumberInput > div > div > input:focus {
            border: 1px solid #4A90E2 !important;
            box-shadow: 0 0 5px rgba(74, 144, 226, 0.5) !important;
        }

        /* Selectboxes */
        .stSelectbox > div > div > div {
            border-radius: 8px !important;
            border: 1px solid rgba(150, 150, 150, 0.3) !important;
        }

        /* Cards / Expanders */
        .streamlit-expanderHeader, div[data-testid="stExpander"] > details {
            border-radius: 8px !important;
            border: 1px solid rgba(150, 150, 150, 0.2) !important;
            background-color: rgba(150, 150, 150, 0.05) !important;
            transition: background-color 0.3s ease;
        }
        div[data-testid="stExpander"]:hover > details {
            background-color: rgba(150, 150, 150, 0.1) !important;
        }

        /* Metrics */
        div[data-testid="metric-container"] {
            background-color: rgba(150, 150, 150, 0.05);
            border: 1px solid rgba(150, 150, 150, 0.2);
            border-radius: 10px;
            padding: 1rem;
            transition: transform 0.3s ease, box-shadow 0.3s ease;
        }
        div[data-testid="metric-container"]:hover {
            transform: translateY(-3px);
            box-shadow: 0 6px 12px rgba(0,0,0,0.1);
        }

        /* Tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 1rem;
        }
        .stTabs [data-baseweb="tab"] {
            padding: 0.5rem 1rem;
            border-radius: 8px 8px 0 0;
            font-weight: 500;
        }

    </style>
    """
    st.markdown(custom_css, unsafe_allow_html=True)
