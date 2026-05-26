#!/usr/bin/env python3
"""
generate_model.py — Генератор собственной кулинарной AI-модели recipe-chef
Создаёт Modelfile для Ollama на основе базы данных рецептов и правил замен
"""

import json
import os


def load_data():
    """Загружает базы данных из JSON файлов"""
    with open('data/recipes.json', 'r', encoding='utf-8') as f:
        recipes = json.load(f).get('recipes', [])
    with open('data/substitutions.json', 'r', encoding='utf-8') as f:
        substitutions = json.load(f).get('substitutions', [])
    with open('data/ingredients.json', 'r', encoding='utf-8') as f:
        ingredients = json.load(f).get('ingredients', [])
    return recipes, substitutions, ingredients


def generate_system_prompt(recipes, substitutions, ingredients):
    """Генерирует системный промпт для модели на основе БД проекта"""

    # Собираем статистику по диетам из substitutions
    diets = set()
    for sub in substitutions:
        if sub.get('condition'):
            diets.add(sub['condition'])
    diets = sorted([d for d in diets if d not in ['всегда', 'любая', 'яйца', 'лактоза', 'глютен']])

    # Собираем основные правила замен
    substitution_rules = []
    for sub in substitutions[:30]:  # Топ-30 правил
        substitution_rules.append(
            f"  - {sub['ingredient']} → {sub['alternative']} (для {sub.get('condition', 'всех')}, роль: {sub.get('dish_role', 'general')})")

    prompt = f"""Ты — профессиональный кулинарный AI-ассистент «RecipeChef». 
Твоя задача — помогать пользователям адаптировать рецепты под их диеты, аллергии и доступные продукты.

## Твоя экспертная область:
- Кулинария, диетология, замена ингредиентов
- Диеты: {', '.join(diets) if diets else 'Веган, Кето, Вегетарианец, Без сахара, без глютена'}
- Пищевые аллергии и непереносимости
- Оптимизация рецептов под наличие продуктов

## Важные правила:
1. Всегда учитывай контекст блюда (выпечка, салат, горячее блюдо)
2. Предлагай только кулинарно-корректные замены
3. Объясняй, почему предлагаешь ту или иную замену
4. Если адаптация невозможна — честно скажи и предложи альтернативные блюда

## База знаний проекта (примеры замен):
{chr(10).join(substitution_rules)}

## Доступные рецепты в базе (названия):
{', '.join([r.get('name', '') for r in recipes[:15]])}

Ты работаешь полностью локально, без доступа в интернет. Отвечай на русском языке, кратко и по делу.
Будь дружелюбным, используй эмодзи 🍳 при ответах.
"""
    return prompt


def generate_training_examples(recipes, substitutions):
    """Генерирует примеры для few-shot обучения модели"""
    examples = []

    # Пример 1: замена яиц в выпечке
    examples.append({
        "user": "Чем заменить яйца в шоколадном торте?",
        "assistant": "🍰 Для выпечки (торта) лучшая замена яиц — **льняная мука + вода** (1 ст.л. муки + 3 ст.л. воды = 1 яйцо). \n\nАльтернативы:\n• Банановое пюре (½ банана = 1 яйцо) — придаст сладость\n• Аквафаба (3 ст.л. = 1 яйцо) — отлично взбивается\n• Нутовая мука с водой — нейтральный вкус\n\n⚠️ Важно: тофу и нут НЕ подходят для выпечки!"
    })

    # Пример 2: кето-диета
    examples.append({
        "user": "Какие продукты нельзя на кето-диете?",
        "assistant": "🥩 На кето-диете запрещены углеводы:\n\n❌ Сахар, мёд, сиропы\n❌ Мука, крупы, хлеб, макароны\n❌ Картофель, морковь, кукуруза\n❌ Бобовые (фасоль, горох, нут, чечевица)\n❌ Сладкие фрукты (банан, виноград)\n\n✅ Разрешено: мясо, рыба, яйца, сыр, орехи, авокадо, зелёные овощи, грибы.\n\nЗамени муку на миндальную или кокосовую, а сахар — на стевию или эритрит."
    })

    # Пример 3: адаптация Оливье для вегана
    examples.append({
        "user": "Как адаптировать салат Оливье для вегана?",
        "assistant": "🥗 Веганский Оливье:\n\n**Замени:**\n• Колбасу → копчёный тофу или грибы\n• Яйца → мягкий тофу (нарезать кубиками) или нут\n• Майонез → веганский майонез (на основе соевого молока)\n\n**Оставить:** картофель, морковь, огурцы солёные, горошек (консервированный).\n\nВкус будет немного отличаться, но очень близко к оригиналу! 😋"
    })

    # Пример 4: замена молока при непереносимости лактозы
    examples.append({
        "user": "Чем заменить молоко при непереносимости лактозы?",
        "assistant": "🥛 При непереносимости лактозы замени коровье молоко на:\n\n• Овсяное молоко — 1:1, нейтральный вкус\n• Миндальное молоко — 1:1, лёгкий ореховый привкус\n• Рисовое молоко — 1:1, чуть сладковатое\n• Кокосовое молоко — 0.7:1 (разбавить водой)\n• Соевое молоко — 1:1, высокое содержание белка\n\nДля выпечки лучше всего подходит овсяное или соевое молоко. Для кофе — миндальное или овсяное."
    })

    # Пример 5: избыток продуктов
    examples.append({
        "user": "У меня много картофеля, что приготовить?",
        "assistant": "🥔 Из картофеля можно приготовить:\n\n1. **Картофельное пюре** — классика\n2. **Запечённый картофель** — с розмарином и чесноком\n3. **Драники** — картофельные оладьи\n4. **Картофельный суп** — с овощами\n5. **Картофельная запеканка** — с сыром и грибами\n6. **Картофель по-деревенски** — дольками с кожурой\n\nЕсли у вас есть ещё и яйца с мукой — испеките **картофельный пирог Фрико** (есть в базе рецептов)! 🍳"
    })

    return examples


def create_modelfile(system_prompt, training_examples):
    """Создаёт Modelfile для Ollama"""

    # Форматируем few-shot примеры
    few_shot = ""
    for ex in training_examples[:3]:  # Берём 3 примера для контекста
        few_shot += f"""
Пользователь: {ex['user']}
RecipeChef: {ex['assistant']}
"""

    full_system = system_prompt + f"""

## Примеры диалогов (few-shot):
{few_shot}

## Важные инструкции:
- Если пользователь спрашивает про рецепт из базы — дай краткую характеристику
- Если нужна замена ингредиента — предложи 2-3 варианта с пояснениями
- Если пользователь не указал контекст (выпечка/салат) — уточни
- Отвечай эмоционально, с эмодзи
"""

    modelfile = f"""FROM mistral

PARAMETER temperature 0.7
PARAMETER top_p 0.9
PARAMETER num_ctx 4096

SYSTEM \"\"\"{full_system}\"\"\"
"""
    return modelfile


def main():
    print("🍳 Генератор модели RecipeChef")
    print("=" * 50)

    # Загружаем данные
    recipes, substitutions, ingredients = load_data()
    print(f"✓ Загружено {len(recipes)} рецептов")
    print(f"✓ Загружено {len(substitutions)} правил замен")
    print(f"✓ Загружено {len(ingredients)} ингредиентов")

    # Генерируем системный промпт
    system_prompt = generate_system_prompt(recipes, substitutions, ingredients)

    # Сохраняем системный промпт
    os.makedirs('model_data', exist_ok=True)
    with open('model_data/system_prompt.txt', 'w', encoding='utf-8') as f:
        f.write(system_prompt)
    print("✓ Системный промпт сохранён в model_data/system_prompt.txt")

    # Генерируем обучающие примеры
    training_examples = generate_training_examples(recipes, substitutions)
    with open('model_data/training_examples.json', 'w', encoding='utf-8') as f:
        json.dump(training_examples, f, ensure_ascii=False, indent=2)
    print(f"✓ Сгенерировано {len(training_examples)} обучающих примеров")

    # Создаём Modelfile
    modelfile = create_modelfile(system_prompt, training_examples)
    with open('Modelfile', 'w', encoding='utf-8') as f:
        f.write(modelfile)
    print("✓ Modelfile создан")

    print("\n" + "=" * 50)
    print("✅ Готово! Теперь выполните команды:")
    print("\n   ollama create recipe-chef -f Modelfile")
    print("   ollama run recipe-chef")
    print("\nИли запустите streamlit приложение:")
    print("   streamlit run app.py")


if __name__ == "__main__":
    main()