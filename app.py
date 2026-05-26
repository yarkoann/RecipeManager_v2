"""
app.py — Умный адаптер рецептов «RecipeManager» v3.0
С собственной локальной AI-моделью recipe-chef (Ollama)
"""

import streamlit as st
import json
import os
import re
from datetime import datetime

# Импорт модулей
from modules.recipe_manager import RecipeManager
from modules.recipe_adapter import RecipeAdapter
from modules.diet_analyzer import diet_analyzer, DishContextClassifier
from modules.ollama_client import ollama_client

# Конфигурация страницы
st.set_page_config(
    page_title="RecipeManager — AI-кулинар",
    page_icon="🍳",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Загрузка CSS
def load_css():
    css_file = "static/css/style.css"
    if os.path.exists(css_file):
        with open(css_file, 'r', encoding='utf-8') as f:
            st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)

load_css()

# Инициализация
adapter = RecipeAdapter()

# ─────────────────────────────────────────────────────────────────────────────
#  UI
# ─────────────────────────────────────────────────────────────────────────────

st.markdown('<h1 class="main-header">🍳 RecipeManager — AI-кулинарный помощник</h1>', unsafe_allow_html=True)

# Статус AI-модели
if ollama_client.is_available():
    st.success("🤖 **Собственная AI-модель recipe-chef активна!** Задавай любые кулинарные вопросы.")
else:
    st.warning("⚠️ Модель recipe-chef не найдена. Выполните: `ollama create recipe-chef -f Modelfile`")

# Вкладки
tab1, tab2, tab3, tab4 = st.tabs([
    "🔍 Адаптация рецепта",
    "🤖 Чат с AI-шефом",
    "📚 База рецептов",
    "➕ Добавить рецепт"
])

# ─────────────────────────────────────────────────────────────────────────────
#  Вкладка 1: Адаптация рецепта
# ─────────────────────────────────────────────────────────────────────────────
with tab1:
    st.header("Адаптируй рецепт под свои продукты")

    col1, col2 = st.columns([1, 1])

    with col1:
        recipes = adapter.manager.get_all_recipes()
        if recipes:
            recipe_names = [r['name'] for r in recipes]
            selected_name = st.selectbox("Выбери рецепт", recipe_names)
            selected_recipe = next(r for r in recipes if r['name'] == selected_name)

            # Показываем ингредиенты рецепта (без expander, просто текст)
            st.markdown("**📖 Ингредиенты рецепта:**")
            for ing in selected_recipe.get('ingredients', []):
                if ing.get('by_taste'):
                    st.markdown(f"• {ing['name']} — по вкусу")
                else:
                    st.markdown(f"• {ing['name']} — {ing.get('quantity', '?')} {ing.get('unit', '')}")
        else:
            st.warning("Нет рецептов в базе")
            selected_recipe = None

    with col2:
        user_products = st.text_area(
            "📦 Твои продукты (через запятую)",
            placeholder="мука 500г, яйца 3 шт, молоко 200мл, горох 1 банка",
            height=100
        )
        allergies = st.text_input("🚫 Аллергии (через запятую)", placeholder="лактоза, глютен, яйца")
        diet = st.selectbox("🥗 Диета", ["Нет", "Веган", "Вегетарианец", "Кето", "Без сахара", "без глютена"])

    if selected_recipe and st.button("🚀 Адаптировать", type="primary", use_container_width=True):
        allergies_list = [a.strip().lower() for a in allergies.split(',') if a.strip()]

        with st.spinner("🍳 ИИ анализирует рецепт..."):
            result = adapter.adapt_recipe(
                selected_recipe,
                user_products or "",
                allergies_list,
                diet if diet != "Нет" else None
            )

        st.markdown("---")

        # Результат адаптации
        st.subheader(f"📋 {result['recipe_name']}")

        # Контекст блюда
        ctx = result.get('dish_context', {})
        if ctx.get('egg_role'):
            labels = {
                "egg_dish": "🍳 Яйца — основа блюда",
                "leavening": "🧁 Яйца — разрыхлитель (выпечка)",
                "binder": "🥩 Яйца — связующий агент",
                "garnish": "🥗 Яйца — компонент салата"
            }
            if ctx['egg_role'] in labels:
                st.info(labels[ctx['egg_role']])

        # Масштабирование
        if result['scale_factor'] != 1.0:
            if result['scale_factor'] < 1.0:
                st.info(f"📉 Рецепт уменьшен на {int((1-result['scale_factor'])*100)}%")
            else:
                st.info(f"📈 Рецепт увеличен в {result['scale_factor']:.1f} раз")


        # Замены (отдельный expander, не вложенный)
        if result.get('substitutions'):
            with st.expander("🔄 Выполненные замены"):
                for sub in result['substitutions']:
                    st.markdown(f"**{sub['original']}** → **{sub['alternative']}**")
                    st.caption(f"Причина: {sub['reason']} | Уверенность: {int(sub.get('confidence', 0.8)*100)}%")

        # Проблемы с диетой/аллергиями
        if result.get('diet_issues'):
            with st.expander("🥗 Проблемы с диетой"):
                for d in result['diet_issues']:
                    st.markdown(f"• {d['name']} — не соответствует диете {d.get('diet', '')}")

        # Ингредиенты после адаптации
        st.markdown("### 🛒 Ингредиенты:")
        for ing in result['ingredients']:
            if ing.get('by_taste'):
                st.markdown(f"• {ing['name']} — по вкусу")
            elif ing.get('missing'):
                st.markdown(f"• ~~{ing['name']}~~ ❌ — {ing.get('quantity', '?')} {ing.get('unit', '')} (не хватает)")
            elif ing.get('is_substitute'):
                st.markdown(f"• **{ing['name']}** 🔄 — {ing.get('quantity', '?')} {ing.get('unit', '')} (замена {ing.get('original_name', '')})")
            elif ing.get('limited'):
                st.markdown(f"• **{ing['name']}** ⚠️ — {ing.get('quantity', '?')} {ing.get('unit', '')} (нужно {ing.get('original_quantity', '?')} {ing.get('unit', '')})")
            else:
                st.markdown(f"• {ing['name']} — {ing.get('quantity', '?')} {ing.get('unit', '')}")



        if result.get('allergy_issues'):
            with st.expander("🚫 Аллергены"):
                for a in result['allergy_issues']:
                    st.markdown(f"• {a['name']} — содержит аллерген: {a.get('allergen', '')}")

        # Избыток продуктов
        if result.get('excess'):
            with st.expander("📦 Избыток продуктов"):
                for e in result['excess']:
                    st.markdown(f"• {e['name']}: нужно {e['recipe_needs']}{e['unit']}, у вас {e['user_has']}{e['unit']} (останется {e['excess']}{e['unit']})")

        # Шаги приготовления (отдельный expander)
        if result.get('steps'):
            with st.expander("📋 Шаги приготовления"):
                for i, step in enumerate(result['steps'], 1):
                    st.write(f"{i}. {step}")

        # AI-комментарий
        if ollama_client.is_available() and (result.get('substitutions') or result.get('diet_issues')):
            with st.expander("🤖 Совет AI-шефа"):
                advice = ollama_client.adapt_recipe_advice(
                    result['recipe_name'],
                    [ing['name'] for ing in result['ingredients'][:5]],
                    "адаптированный",
                    [s['original'] for s in result.get('substitutions', [])]
                )
                st.markdown(advice)

# ─────────────────────────────────────────────────────────────────────────────
#  Вкладка 2: Чат с AI-шефом
# ─────────────────────────────────────────────────────────────────────────────
with tab2:
    st.header("🤖 Поговори с AI-шефом (recipe-chef)")

    if not ollama_client.is_available():
        st.error("Модель recipe-chef не найдена. Выполните команду:\n```bash\nollama create recipe-chef -f Modelfile\n```")
    else:
        if 'chat_history' not in st.session_state:
            st.session_state.chat_history = []

        # Отображение истории
        for msg in st.session_state.chat_history:
            if msg['role'] == 'user':
                st.markdown(f"**🧑 Вы:** {msg['content']}")
            else:
                st.markdown(f"**🍳 AI-шеф:** {msg['content']}")
                st.markdown("---")

        # Быстрые вопросы
        st.markdown("### 💡 Быстрые вопросы:")
        quick_questions = [
            "Чем заменить яйца в выпечке?",
            "Что нельзя есть на кето-диете?",
            "Как адаптировать Оливье для вегана?",
            "Чем заменить молоко при непереносимости лактозы?",
        ]
        cols = st.columns(4)
        for i, q in enumerate(quick_questions):
            if cols[i % 4].button(q, key=f"quick_{i}"):
                st.session_state.chat_history.append({"role": "user", "content": q})
                with st.spinner("🍳 Шеф думает..."):
                    response = ollama_client.chat(st.session_state.chat_history)
                st.session_state.chat_history.append({"role": "assistant", "content": response})
                st.rerun()

        # Поле ввода
        st.markdown("---")
        user_input = st.text_input("Задай вопрос AI-шефу:", placeholder="Например: чем заменить сахар в торте?")
        if st.button("Отправить", type="primary"):
            if user_input.strip():
                st.session_state.chat_history.append({"role": "user", "content": user_input})
                with st.spinner("🍳 Шеф думает..."):
                    response = ollama_client.chat(st.session_state.chat_history)
                st.session_state.chat_history.append({"role": "assistant", "content": response})
                st.rerun()

        # Кнопка очистки
        if st.button("🗑️ Очистить диалог"):
            st.session_state.chat_history = []
            st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
#  Вкладка 3: База рецептов
# ─────────────────────────────────────────────────────────────────────────────
with tab3:
    st.header("📚 Все рецепты")

    recipes = adapter.manager.get_all_recipes()
    if recipes:
        for recipe in recipes:
            with st.expander(f"🍽️ {recipe['name']}"):
                st.markdown(f"**Категория:** {recipe.get('category', '—')}")
                st.markdown(f"**Время:** {recipe.get('time', '?')} мин | **Сложность:** {recipe.get('difficulty', '—')}")
                st.markdown("**Ингредиенты:**")
                for ing in recipe.get('ingredients', []):
                    if ing.get('by_taste'):
                        st.markdown(f"• {ing['name']} — по вкусу")
                    else:
                        st.markdown(f"• {ing['name']} — {ing.get('quantity', '?')} {ing.get('unit', '')}")

                if recipe.get('steps'):
                    st.markdown("**📖 Шаги приготовления:**")
                    for i, step in enumerate(recipe['steps'], 1):
                        st.write(f"{i}. {step}")
    else:
        st.info("База рецептов пуста. Добавьте первый рецепт во вкладке «Добавить рецепт».")

# ─────────────────────────────────────────────────────────────────────────────
#  Вкладка 4: Добавить рецепт
# ─────────────────────────────────────────────────────────────────────────────
with tab4:
    st.header("➕ Добавить новый рецепт")

    with st.form("add_recipe"):
        name = st.text_input("Название рецепта")
        category = st.selectbox("Категория", ["завтраки", "супы", "основные", "десерты", "салаты", "выпечка", "соусы", "другие"])
        servings = st.number_input("Количество порций", min_value=1, value=2)

        ingredients_text = st.text_area(
            "Ингредиенты (каждый с новой строки)",
            placeholder="мука 200г\nяйца 2 шт\nмолоко 100мл\nсоль по вкусу",
            height=150
        )

        steps_text = st.text_area("Шаги приготовления", height=150)
        time_val = st.number_input("Время приготовления (мин)", min_value=5, value=30)
        difficulty = st.selectbox("Сложность", ["легкая", "средняя", "сложная"])

        if st.form_submit_button("💾 Сохранить рецепт", type="primary", use_container_width=True):
            if name and ingredients_text:
                # Парсинг ингредиентов
                ingredients = []
                for line in ingredients_text.strip().split('\n'):
                    line = line.strip()
                    if not line:
                        continue

                    if 'по вкусу' in line.lower():
                        ing_name = line.replace('по вкусу', '').strip()
                        ingredients.append({"name": ing_name, "quantity": None, "unit": "", "by_taste": True})
                    else:
                        match = re.search(r'([а-яА-Я\s]+?)\s+(\d+[.,]?\d*)\s*(г|мл|шт|ст\.л|ч\.л|кг|банка)?', line)
                        if match:
                            ing_name = match.group(1).strip()
                            qty = float(match.group(2).replace(',', '.'))
                            unit = match.group(3) or 'г'
                            ingredients.append({"name": ing_name, "quantity": qty, "unit": unit, "by_taste": False})
                        else:
                            ingredients.append({"name": line, "quantity": 100, "unit": "г", "by_taste": False})

                steps = [s.strip() for s in steps_text.strip().split('\n') if s.strip()]

                new_recipe = {
                    "name": name,
                    "category": category,
                    "ingredients": ingredients,
                    "steps": steps,
                    "time": time_val,
                    "difficulty": difficulty,
                    "servings": servings
                }

                recipe_id = adapter.manager.add_recipe(new_recipe)
                if recipe_id:
                    st.success(f"✅ Рецепт '{name}' добавлен (ID: {recipe_id})!")
                    st.rerun()
                else:
                    st.error("Рецепт с таким названием уже существует!")
            else:
                st.error("Заполните название и ингредиенты!")

# Footer
st.markdown("---")
st.markdown(
    "<center>🍳 RecipeManager v3.0 — с собственной AI-моделью recipe-chef | Курсовая работа по ИИ</center>",
    unsafe_allow_html=True
)