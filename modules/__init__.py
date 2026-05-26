"""
Модули проекта RecipeManager v3.0
"""
from .recipe_manager import RecipeManager
from .recipe_adapter import RecipeAdapter
from .diet_analyzer import DietAnalyzer, DishContextClassifier, diet_analyzer
from .ollama_client import OllamaClient, ollama_client

__all__ = [
    'RecipeManager',
    'RecipeAdapter',
    'DietAnalyzer',
    'DishContextClassifier',
    'diet_analyzer',
    'OllamaClient',
    'ollama_client'
]