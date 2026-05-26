"""
recipe_manager.py — Управление рецептами (CRUD) с JSON-хранилищем
"""

import json
import os
from typing import List, Dict, Optional


class RecipeManager:
    """Менеджер для работы с рецептами, ингредиентами и заменами"""

    def __init__(self,
                 recipes_file="data/recipes.json",
                 ingredients_file="data/ingredients.json",
                 substitutions_file="data/substitutions.json"):
        self.recipes_file = recipes_file
        self.ingredients_file = ingredients_file
        self.substitutions_file = substitutions_file

        self.recipes = self._load_json(recipes_file).get("recipes", [])
        self.ingredients = self._load_json(ingredients_file).get("ingredients", [])
        self.substitutions = self._load_json(substitutions_file).get("substitutions", [])

    def _load_json(self, filename: str) -> dict:
        """Загружает JSON файл"""
        try:
            if os.path.exists(filename):
                with open(filename, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Ошибка загрузки {filename}: {e}")
        return {}

    def _save_json(self, data: dict, filename: str) -> bool:
        """Сохраняет данные в JSON файл"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"Ошибка сохранения {filename}: {e}")
            return False

    # ─── Рецепты ──────────────────────────────────────────────────────────────
    def get_all_recipes(self) -> List[dict]:
        return self.recipes

    def get_recipe_by_id(self, recipe_id: int) -> Optional[dict]:
        return next((r for r in self.recipes if r.get("id") == recipe_id), None)

    def get_recipe_by_name(self, name: str) -> Optional[dict]:
        return next((r for r in self.recipes if r.get("name", "").lower() == name.lower()), None)

    def get_recipes_by_category(self, category: str) -> List[dict]:
        return [r for r in self.recipes if r.get("category") == category]

    def search_recipes(self, query: str) -> List[dict]:
        q = query.lower()
        return [r for r in self.recipes if q in r.get("name", "").lower()]

    def add_recipe(self, recipe: dict) -> Optional[int]:
        """Добавляет новый рецепт, возвращает ID"""
        # Проверка на дубликат имени
        if self.get_recipe_by_name(recipe.get("name", "")):
            return None

        new_id = max([r.get("id", 0) for r in self.recipes] + [0]) + 1
        recipe["id"] = new_id
        self.recipes.append(recipe)

        if self._save_json({"recipes": self.recipes}, self.recipes_file):
            return new_id
        return None

    def update_recipe(self, recipe_id: int, updated_data: dict) -> bool:
        for i, recipe in enumerate(self.recipes):
            if recipe.get("id") == recipe_id:
                updated_data["id"] = recipe_id
                self.recipes[i] = updated_data
                return self._save_json({"recipes": self.recipes}, self.recipes_file)
        return False

    def delete_recipe(self, recipe_id: int) -> bool:
        before = len(self.recipes)
        self.recipes = [r for r in self.recipes if r.get("id") != recipe_id]
        if len(self.recipes) < before:
            return self._save_json({"recipes": self.recipes}, self.recipes_file)
        return False

    # ─── Поиск по продуктам ───────────────────────────────────────────────────
    def search_by_available_ingredients(self, user_products: List[dict]) -> List[dict]:
        """Ищет рецепты по доступным продуктам"""
        user_names = {p.get('name', '').lower() for p in user_products if p.get('name')}
        results = []

        for recipe in self.recipes:
            required = [ing for ing in recipe.get('ingredients', [])
                        if not ing.get('by_taste') and ing.get('quantity') is not None]

            if not required:
                continue

            matched = 0
            for ing in required:
                ing_name = ing.get('name', '').lower()
                if any(ing_name in u or u in ing_name for u in user_names):
                    matched += 1

            pct = round(matched / len(required) * 100) if required else 0

            results.append({
                'recipe': recipe,
                'matched': matched,
                'total': len(required),
                'pct': pct,
                'missing': len(required) - matched
            })

        results.sort(key=lambda x: x['pct'], reverse=True)
        return results

    # ─── Ингредиенты и замены ─────────────────────────────────────────────────
    def get_ingredient_info(self, name: str) -> Optional[dict]:
        """Возвращает информацию об ингредиенте"""
        name_lower = name.lower()
        for ing in self.ingredients:
            if ing.get("name", "").lower() == name_lower:
                return ing
        return None

    def find_substitutions(self, ingredient_name: str, condition: str = None) -> List[dict]:
        """Находит замены для ингредиента"""
        result = []
        ing_lower = ingredient_name.lower()

        for sub in self.substitutions:
            sub_ing = sub.get("ingredient", "").lower()
            if sub_ing == ing_lower or ing_lower in sub_ing or sub_ing in ing_lower:
                if condition is None:
                    result.append(sub)
                elif sub.get("condition", "").lower() == condition.lower():
                    result.append(sub)
                elif sub.get("condition") in ["всегда", "любая"]:
                    result.append(sub)

        return result