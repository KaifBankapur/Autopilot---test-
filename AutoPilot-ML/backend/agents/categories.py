"""
App categories and fallback logic for AutoPilot-ML.
"""
from typing import Dict, Any, List

CATEGORIES = {
    "ml_regression": {
        "keywords": ["predict", "price", "forecast", "regression"],
        "technologies": ["scikit-learn", "FastAPI", "Gradio"],
        "plan": [
            {"name": "data_preparation", "agent": "ml_engineer", "description": "Prepare dataset for regression."},
            {"name": "model_training", "agent": "ml_engineer", "description": "Train regression model."},
            {"name": "backend_api", "agent": "backend_engineer", "description": "Create FastAPI regression endpoint."},
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create Gradio UI."}
        ]
    },
    "ml_classification": {
        "keywords": ["classify", "detect", "spam", "sentiment", "classification"],
        "technologies": ["scikit-learn", "FastAPI", "Gradio"],
        "plan": [
            {"name": "data_preparation", "agent": "ml_engineer", "description": "Prepare dataset for classification."},
            {"name": "model_training", "agent": "ml_engineer", "description": "Train classification model."},
            {"name": "backend_api", "agent": "backend_engineer", "description": "Create FastAPI classification endpoint."},
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create Gradio UI."}
        ]
    },
    "3d_website": {
        "keywords": ["3d", "three.js", "webgl", "rotating", "orbit"],
        "technologies": ["React", "Three.js", "GSAP"],
        "plan": [
            {"name": "backend_api", "agent": "backend_engineer", "description": "Create basic FastAPI server."},
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create 3D Three.js website."}
        ]
    },
    "dashboard": {
        "keywords": ["dashboard", "analytics", "metrics", "chart"],
        "technologies": ["React", "Recharts", "FastAPI"],
        "plan": [
            {"name": "backend_api", "agent": "backend_engineer", "description": "Create FastAPI analytics endpoints."},
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create React dashboard UI."}
        ]
    },
    "data_visualization": {
        "keywords": ["visualize", "plot", "heatmap", "d3"],
        "technologies": ["Plotly", "Dash", "pandas"],
        "plan": [
            {"name": "backend_api", "agent": "backend_engineer", "description": "Create data processing API."},
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create data visualization UI."}
        ]
    },
    "ecommerce": {
        "keywords": ["shop", "store", "cart", "checkout"],
        "technologies": ["React", "FastAPI", "SQLite"],
        "plan": [
            {"name": "backend_api", "agent": "backend_engineer", "description": "Create e-commerce API and DB models."},
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create shop frontend."}
        ]
    },
    "chatbot": {
        "keywords": ["chatbot", "assistant", "conversational"],
        "technologies": ["FastAPI", "Ollama", "Gradio"],
        "plan": [
            {"name": "backend_api", "agent": "backend_engineer", "description": "Create chat API connecting to LLM."},
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create chat UI."}
        ]
    },
    "portfolio": {
        "keywords": ["portfolio", "landing page", "resume"],
        "technologies": ["React", "GSAP", "Framer Motion"],
        "plan": [
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create animated portfolio website."}
        ]
    },
    "rest_api": {
        "keywords": ["api", "crud", "microservice"],
        "technologies": ["FastAPI", "SQLite", "SQLAlchemy"],
        "plan": [
            {"name": "backend_api", "agent": "backend_engineer", "description": "Create full REST API with CRUD operations."}
        ]
    },
    "game": {
        "keywords": ["game", "score", "level", "player"],
        "technologies": ["JavaScript", "Canvas", "Three.js"],
        "plan": [
            {"name": "frontend_ui", "agent": "frontend_engineer", "description": "Create browser-based game."}
        ]
    }
}

def detect_category(user_request: str) -> str:
    """Detect the category of the request based on keywords."""
    req = user_request.lower()
    best_match = "rest_api" # Default fallback
    max_hits = 0
    
    for cat_name, cat_data in CATEGORIES.items():
        hits = sum(1 for kw in cat_data["keywords"] if kw in req)
        if hits > max_hits:
            max_hits = hits
            best_match = cat_name
            
    return best_match

def ensure_packaging_step(plan: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Ensure integration_agent step exists in any plan.
    
    Without this, fallback template plans silently skip packaging
    and the generated app never gets Dockerized, zipped, or gets a README.
    """
    agents_used = {s.get("agent", "") for s in plan}
    if "integration_agent" not in agents_used and "integration" not in agents_used:
        plan.append({
            "name": "package_app",
            "agent": "integration_agent",
            "description": "Package all generated artifacts (backend, frontend, models) into a Docker Compose setup with README and downloadable zip.",
            "optional": True,  # Don't block the whole workflow if packaging fails
        })
    return plan


def get_template_plan(category_id: str) -> List[Dict[str, Any]]:
    """Get the fallback plan template for a category."""
    cat = CATEGORIES.get(category_id)
    if not cat:
        cat = CATEGORIES["rest_api"]
    # Always include packaging step
    return ensure_packaging_step(list(cat["plan"]))
