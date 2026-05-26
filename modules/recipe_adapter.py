"""
recipe_adapter.py — Адаптация рецептов под продукты пользователя
"""

import re
from typing import List, Dict, Optional
from .diet_analyzer import DietAnalyzer, DishContextClassifier, diet_analyzer

# Конвертация банок в граммы
CAN_GRAMS: Dict[str, int] = {
    "горох": 400, "фасоль": 400, "кукуруза": 340, "нут": 400,
    "чечевица": 400, "томаты": 400, "огурцы": 400, "грибы": 400,
    "оливки": 300, "тунец": 185, "сардины": 185,
}


class RecipeAdapter:
    """Адаптер рецептов — основная логика замен и масштабирования"""

    def __init__(self):
        from .recipe_manager import RecipeManager
        self.manager = RecipeManager()
        self.substitution_confidence: Dict[str, float] = {}

    def can_to_grams(self, product_name: str, cans: float) -> float:
        """Конвертирует банки в граммы"""
        return cans * CAN_GRAMS.get(product_name.lower(), 400)

    def normalize_ingredient_name(self, name: str) -> str:
        """Нормализует название ингредиента (синонимы)"""
        name_lower = name.lower().strip()

        synonyms = {
            "горошек": "горох",
            "консервированный горох": "горох",
            "консервированный горошек": "горох",
            "баночный горох": "горох",
            "картошка": "картофель",
            "куриное филе": "курица",
            "куриная грудка": "курица",
            "свинина": "мясо",
            "говядина": "мясо",
            "коровье молоко": "молоко",
        }

        if name_lower in synonyms:
            return synonyms[name_lower]

        for key, value in synonyms.items():
            if key in name_lower:
                return value

        return name_lower

    def parse_user_products(self, text: str) -> List[dict]:
        """Парсит текстовый ввод продуктов пользователя"""
        products = []

        for item in text.split(','):
            item = item.strip()
            if not item:
                continue

            is_canned = any(w in item for w in ['консервированный', 'консервированная',
                                                'банка', 'баночный'])

            match = re.search(r'([а-яА-Я\s]+?)\s+(\d+[.,]?\d*)\s*(банка|банки|г|мл|шт|ст\.л|ч\.л|кг)?', item)

            if match:
                name = self.normalize_ingredient_name(match.group(1).strip())
                qty = float(match.group(2).replace(',', '.'))
                unit = match.group(3) or 'шт'

                if is_canned and unit == 'шт':
                    unit = 'банка'
                if unit in ['банка', 'банки', 'б']:
                    unit = 'банка'

                products.append({'name': name, 'quantity': qty, 'unit': unit})
            else:
                name = self.normalize_ingredient_name(item)
                unit = 'банка' if is_canned else 'шт'
                products.append({'name': name, 'quantity': None, 'unit': unit})

        return products

    def _expand_allergies(self, allergies: List[str]) -> List[str]:
        """Расширяет список аллергенов (лактоза → молоко, молочные продукты)"""
        ALLERGEN_GROUPS = {
            'молоко': ['молоко', 'лактоза'],
            'лактоза': ['лактоза', 'молоко'],
            'яйца': ['яйца'],
            'глютен': ['глютен', 'пшеница'],
            'орехи': ['орехи', 'миндаль', 'фундук'],
        }

        expanded = []
        for a in allergies:
            a_low = a.lower().strip()
            if a_low in ALLERGEN_GROUPS:
                expanded.extend(ALLERGEN_GROUPS[a_low])
            else:
                expanded.append(a_low)

        return list(set(expanded))

    def _calculate_servings(self, ingredients: List[dict], manual_servings: int = None) -> int:
        """Рассчитывает количество порций"""
        if manual_servings and manual_servings > 0:
            return manual_servings

        total_weight, liquid_volume = 0, 0

        for ing in ingredients:
            if ing.get('by_taste') or ing.get('quantity') is None:
                continue

            qty = ing['quantity']
            unit = ing.get('unit', '')

            if unit == 'банка':
                total_weight += self.can_to_grams(ing.get('name', ''), qty)
            elif unit == 'г':
                total_weight += qty
            elif unit == 'кг':
                total_weight += qty * 1000
            elif unit == 'мл':
                liquid_volume += qty
            elif unit == 'л':
                liquid_volume += qty * 1000

        if liquid_volume > total_weight * 0.5:
            servings = int((total_weight + liquid_volume) / 300)
        elif total_weight > 1000:
            servings = int(total_weight / 250)
        else:
            servings = int(total_weight / 150)

        return max(1, servings)

    def adapt_recipe(self, recipe: dict, user_products_text: str,
                     allergies: List[str] = None, diet: str = None) -> dict:
        """Главный метод адаптации рецепта"""

        has_user_products = bool(user_products_text and user_products_text.strip())
        user_dict = {}

        if has_user_products:
            user_products = self.parse_user_products(user_products_text)
            user_dict = {p['name']: p for p in user_products}

        recipe_ingredients = recipe.get('ingredients', []).copy()
        processed_allergies = self._expand_allergies(allergies or [])
        dish_context = DishContextClassifier.classify(
            recipe.get('name', ''),
            recipe.get('category', '')
        )

        # Масштабирование рецепта
        scale_factor = 1.0
        if has_user_products:
            min_scale = 1.0
            for ing in recipe_ingredients:
                if ing.get('by_taste') or ing.get('quantity') is None:
                    continue
                if ing['name'] in user_dict:
                    uq = user_dict[ing['name']]['quantity']
                    if uq is not None and uq > 0 and uq < ing['quantity']:
                        min_scale = min(min_scale, uq / ing['quantity'])
            scale_factor = min_scale

        # Адаптация ингредиентов
        scaled_ingredients = []
        missing = []
        short = []
        excess_info = []

        for ing in recipe_ingredients:
            if ing.get('by_taste', False):
                scaled_ingredients.append({**ing, 'quantity': None, 'by_taste': True})
                continue

            if ing.get('quantity') is None:
                scaled_ingredients.append(ing)
                continue

            new_quantity = ing['quantity'] * scale_factor

            if ing['name'] in user_dict:
                uq = user_dict[ing['name']]['quantity']
                if uq is None:
                    scaled_ingredients.append({**ing, 'quantity': round(new_quantity, 1)})
                elif uq == 0:
                    scaled_ingredients.append({**ing, 'quantity': round(new_quantity, 1), 'missing': True})
                    missing.append(ing)
                elif uq >= new_quantity:
                    if uq > new_quantity * 1.05:
                        excess_info.append({
                            'name': ing['name'],
                            'recipe_needs': round(new_quantity, 1),
                            'user_has': uq,
                            'excess': round(uq - new_quantity, 1),
                            'unit': ing['unit']
                        })
                    scaled_ingredients.append({**ing, 'quantity': round(new_quantity, 1)})
                else:
                    scaled_ingredients.append({
                        **ing,
                        'quantity': uq,
                        'limited': True,
                        'original_quantity': round(new_quantity, 1)
                    })
                    short.append({**ing, 'user_quantity': uq, 'shortage': ing['quantity'] - uq})
            else:
                if has_user_products:
                    scaled_ingredients.append({**ing, 'quantity': round(new_quantity, 1), 'missing': True})
                    missing.append(ing)
                else:
                    scaled_ingredients.append({**ing, 'quantity': round(ing['quantity'], 1)})

        # Проверка диеты и аллергий
        diet_issues = []
        problem_allergies = []

        if diet and diet != "Нет":
            for ing in recipe_ingredients:
                compatible, _, _ = diet_analyzer.check_compatibility(ing, diet, dish_context=dish_context)
                if not compatible:
                    diet_issues.append({**ing, 'diet': diet})

        if processed_allergies:
            for ing in recipe_ingredients:
                ing_info = self.manager.get_ingredient_info(ing['name'])
                if ing_info and ing_info.get('allergens'):
                    for allergen in processed_allergies:
                        if allergen.lower() in [a.lower() for a in ing_info['allergens']]:
                            if not any(pa.get('name') == ing['name'] for pa in problem_allergies):
                                problem_allergies.append({**ing, 'allergen': allergen})

        # Подбор замен
        substitutions_made = []

        for ing in diet_issues + problem_allergies:
            search_reason = diet if ing in diet_issues else next(
                (a for a in processed_allergies if a in str(ing.get('allergen', ''))), None
            )

            alternatives = diet_analyzer.find_alternatives(
                ing['name'],
                search_reason,
                dish_context=dish_context
            )

            if alternatives:
                best = alternatives[0]
                substitutions_made.append({
                    'original': ing['name'],
                    'alternative': best['name'],
                    'reason': f"диета {diet}" if ing in diet_issues else f"аллергия на {ing.get('allergen', '')}",
                    'confidence': 0.85,
                    'note': best.get('description', '')
                })

        servings = self._calculate_servings(scaled_ingredients, recipe.get('servings'))

        return {
            'recipe_name': recipe.get('name'),
            'ingredients': scaled_ingredients,
            'missing': missing,
            'short': short,
            'excess': excess_info,
            'diet_issues': diet_issues,
            'allergy_issues': problem_allergies,
            'substitutions': substitutions_made,
            'scale_factor': scale_factor,
            'steps': recipe.get('steps', []),
            'servings': servings,
            'dish_context': dish_context
        }