"""
diet_analyzer.py — Анализ диет, аллергий и контекстных замен
"""

import json
import os
from typing import List, Dict, Optional, Tuple


class DishContextClassifier:
    """Классификатор типа блюда для контекстных замен"""

    SWEET_KEYWORDS = ["торт", "кекс", "пирог", "бисквит", "печенье", "десерт", "выпечка", "блины", "оладьи"]
    SAVORY_KEYWORDS = ["салат", "суп", "котлет", "запеканка", "омлет", "яичница", "оливье", "винегрет"]

    @classmethod
    def classify(cls, recipe_name: str, category: str) -> dict:
        """Определяет тип блюда и роль яиц"""
        name_lower = recipe_name.lower()
        cat_lower = (category or "").lower()
        combined = name_lower + " " + cat_lower

        is_sweet = any(k in combined for k in cls.SWEET_KEYWORDS)
        is_savory = any(k in combined for k in cls.SAVORY_KEYWORDS)
        is_egg_dish = any(k in combined for k in ["омлет", "яичниц", "скрэмбл"])

        if is_egg_dish:
            egg_role = "egg_dish"
        elif is_sweet:
            egg_role = "leavening"
        elif any(k in combined for k in ["котлет", "тефтел", "фарш"]):
            egg_role = "binder"
        elif any(k in combined for k in ["салат", "оливье", "винегрет"]):
            egg_role = "garnish"
        else:
            egg_role = "general"

        return {
            "is_sweet": is_sweet,
            "is_savory": is_savory,
            "is_egg_dish": is_egg_dish,
            "egg_role": egg_role
        }


class DietAnalyzer:
    """Анализатор диетических ограничений и заменителей"""

    def __init__(self):
        self.diet_restrictions = {
            "Кето": {
                "запрещено": ["сахар", "мука", "крупы", "хлеб", "макароны", "картофель",
                              "морковь", "рис", "банан", "бобовые", "горох", "кукуруза"],
                "разрешено": ["мясо", "рыба", "яйца", "сыр", "орехи", "авокадо",
                              "масло", "грибы", "цветная капуста", "брокколи", "тофу"]
            },
            "Веган": {
                "запрещено": ["молоко", "яйца", "масло сливочное", "творог", "сыр",
                              "кефир", "йогурт", "мёд", "мясо", "рыба", "колбаса"],
                "разрешено": ["овощи", "фрукты", "орехи", "бобовые", "масло растительное",
                              "тофу", "нутовая мука", "льняная мука"]
            },
            "Вегетарианец": {
                "запрещено": ["мясо", "рыба", "курица", "морепродукты", "колбаса"],
                "разрешено": ["молоко", "яйца", "сыр", "творог", "овощи", "фрукты", "тофу"]
            },
            "Без сахара": {
                "запрещено": ["сахар", "мёд", "конфеты", "шоколад", "варенье"],
                "разрешено": ["стевия", "эритрит"]
            },
            "без глютена": {
                "запрещено": ["мука", "манка", "пшеница", "овсянка", "хлеб", "макароны"],
                "разрешено": ["рисовая мука", "кукурузная мука", "гречневая мука",
                              "миндальная мука", "нутовая мука"]
            },
            "лактоза": {
                "запрещено": ["молоко", "сливки", "сметана", "йогурт", "творог",
                              "сыр", "кефир", "масло сливочное"],
                "разрешено": ["растительное молоко", "кокосовое молоко", "тофу",
                              "масло растительное"]
            }
        }

        self._load_substitutions()

    def _load_substitutions(self):
        """Загружает правила замен из JSON"""
        try:
            if os.path.exists("data/substitutions.json"):
                with open("data/substitutions.json", 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.substitutions = data.get("substitutions", [])
            else:
                self.substitutions = []
        except Exception:
            self.substitutions = []

    def check_compatibility(self, ingredient: dict, diet: str,
                            dish_context: dict = None) -> Tuple[bool, Optional[str], List[dict]]:
        """Проверяет совместимость ингредиента с диетой"""
        if not diet or diet == "Нет":
            return True, None, None

        name = ingredient.get("name", "").lower().strip()

        if diet in self.diet_restrictions:
            for forbidden in self.diet_restrictions[diet].get("запрещено", []):
                if forbidden.lower() in name or name in forbidden.lower():
                    alternatives = self.find_alternatives(name, diet, dish_context=dish_context)
                    return False, f"Запрещено на диете {diet}", alternatives

        return True, None, None

    def find_alternatives(self, ingredient_name: str, diet: str = None,
                          dish_context: dict = None) -> List[dict]:
        """Находит альтернативы для ингредиента"""
        alternatives = []
        ing_lower = ingredient_name.lower()
        egg_role = (dish_context or {}).get("egg_role", "general")
        is_sweet = (dish_context or {}).get("is_sweet", False)

        for sub in self.substitutions:
            sub_ing = sub.get("ingredient", "").lower()
            if not (sub_ing == ing_lower or ing_lower in sub_ing or sub_ing in ing_lower):
                continue

            condition = sub.get("condition", "")
            if diet and condition.lower() != diet.lower() and condition not in ["всегда", "любая"]:
                continue

            sub_role = sub.get("dish_role")
            if sub_role and sub_role != egg_role and sub_role != "general":
                continue

            alt_name = sub.get("alternative", "")

            # Контекстные ограничения
            if "банан" in alt_name and not is_sweet and egg_role != "egg_dish":
                continue
            if "аквафаба" in alt_name and egg_role == "garnish":
                continue
            if egg_role == "leavening" and any(x in alt_name for x in ["тофу", "нут", "авокадо"]):
                continue

            if not any(a.get("name") == alt_name for a in alternatives):
                alternatives.append({
                    "name": alt_name,
                    "description": sub.get("note", f"Замена: {alt_name}"),
                    "ratio": sub.get("ratio", 1.0),
                    "dish_role": sub_role
                })

        return alternatives

    def get_diet_info(self, diet: str) -> dict:
        """Возвращает информацию о диете"""
        return self.diet_restrictions.get(diet, {})


# Глобальный экземпляр
diet_analyzer = DietAnalyzer()