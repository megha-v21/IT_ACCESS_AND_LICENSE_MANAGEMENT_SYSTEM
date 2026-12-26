from datetime import date

from console.common import run_action
from console.context import AppContext
from console.input_helpers import ask_int


def insights_menu(context: AppContext) -> None:
    while True:
        print("\n--- Insights and recommendations ---")
        print("1. All insights")
        print("2. Risk summary")
        print("3. Ask a question")
        print("4. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            run_action(lambda: _show_insights(context))
        elif choice == 2:
            run_action(lambda: print(
                context.insight_service.risk_summary(date.today())))
        elif choice == 3:
            run_action(lambda: _ask_question(context))
        elif choice == 4:
            return
        else:
            print("Please choose 1 to 4.")


def _show_insights(context: AppContext) -> None:
    insights = context.insight_service.get_insights(date.today())
    if not insights:
        print("No insights right now.")
    for insight in insights:
        print(f"[{insight.category.value}] {insight.message}")


def _ask_question(context: AppContext) -> None:
    questions = context.insight_service.questions()
    for number, question in enumerate(questions, 1):
        print(f"{number}. {question.value}")
    number = ask_int("Question number: ")
    if not 1 <= number <= len(questions):
        print(f"Please choose 1 to {len(questions)}.")
        return
    print(context.insight_service.ask(questions[number - 1], date.today()))
