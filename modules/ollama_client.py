"""
ollama_client.py — Клиент для локальной AI-модели recipe-chef (Ollama)
"""

import requests
import json
from typing import List, Dict, Optional

class OllamaClient:
    """Клиент для взаимодействия с локальной моделью Ollama"""

    def __init__(self, base_url: str = "http://localhost:11434", model_name: str = "recipe-chef"):
        self.base_url = base_url
        self.model_name = model_name
        self._available = None

    def is_available(self) -> bool:
        """Проверяет доступность Ollama и модели"""
        if self._available is not None:
            return self._available

        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=2)
            if response.status_code != 200:
                self._available = False
                return False

            models = response.json().get('models', [])
            for model in models:
                if model.get('name', '').startswith(self.model_name):
                    self._available = True
                    return True

            self._available = False
            return False
        except:
            self._available = False
            return False

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
        """Отправляет сообщение модели и получает ответ"""
        if not self.is_available():
            return f"⚠️ Модель {self.model_name} не доступна. Выполните: `ollama create {self.model_name} -f Modelfile`"

        try:
            payload = {
                "model": self.model_name,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": 500
                }
            }

            response = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=30
            )

            if response.status_code == 200:
                return response.json().get('message', {}).get('content', "Нет ответа от модели")
            else:
                return f"❌ Ошибка API: {response.status_code}"
        except Exception as e:
            return f"❌ Ошибка соединения с Ollama: {str(e)}"

    def adapt_recipe_advice(self, recipe_name: str, ingredients: List[str],
                            adaptation_type: str = "адаптированный",
                            substitutions: List[str] = None) -> str:
        """Генерирует совет по адаптации рецепта"""
        prompt = f"""Дай краткий совет (2-3 предложения) по этому рецепту:
        
Рецепт: {recipe_name}
Ингредиенты: {', '.join(ingredients[:8])}
Тип адаптации: {adaptation_type}
"""
        if substitutions:
            prompt += f"Были заменены: {', '.join(substitutions)}\n"
        prompt += "\nБудь полезным и дружелюбным, используй эмодзи."

        messages = [{"role": "user", "content": prompt}]
        return self.chat(messages, temperature=0.5)


# Глобальный экземпляр
ollama_client = OllamaClient()