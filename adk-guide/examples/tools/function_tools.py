"""Validated Python function tools exposed through the ADK FunctionTool API.

The business functions are pure and independently testable. Importing this
module creates no clients and makes no network requests.

Run with:
    uv run python examples/02_tools/function_tools.py
"""

import asyncio
import os
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types

WEATHER_FIXTURES: dict[str, dict[str, str]] = {
    "london": {"temperature": "15°C", "condition": "Cloudy", "humidity": "78%"},
    "tokyo": {"temperature": "22°C", "condition": "Sunny", "humidity": "55%"},
    "new york": {"temperature": "18°C", "condition": "Partly cloudy", "humidity": "62%"},
}
TEMPERATURE_UNITS = {"celsius", "fahrenheit", "kelvin"}


def lookup_weather(city: str) -> dict[str, str | bool]:
    """Look up deterministic demonstration weather data for a supported city.

    Args:
        city: City name. Supported examples are London, Tokyo and New York.

    Returns:
        A dictionary with an explicit success flag and weather fields, or an
        actionable error for an unsupported city. This is fixture data, not a
        live weather service.
    """
    normalized_city = " ".join(city.split()).casefold()
    if not normalized_city:
        return {"ok": False, "error": "City must not be empty."}
    weather = WEATHER_FIXTURES.get(normalized_city)
    if weather is None:
        return {
            "ok": False,
            "error": f"No demonstration weather data is available for {city.strip()}.",
        }
    return {"ok": True, "city": normalized_city.title(), **weather}


def convert_temperature(
    value: float, from_unit: str, to_unit: str
) -> dict[str, float | str | bool]:
    """Convert a temperature between Celsius, Fahrenheit and Kelvin.

    Args:
        value: Finite numeric temperature.
        from_unit: Source unit: celsius, fahrenheit or kelvin.
        to_unit: Destination unit: celsius, fahrenheit or kelvin.

    Returns:
        A success result containing the converted value and destination unit,
        or a structured validation error.
    """
    source = from_unit.strip().casefold()
    destination = to_unit.strip().casefold()
    if source not in TEMPERATURE_UNITS or destination not in TEMPERATURE_UNITS:
        return {
            "ok": False,
            "error": "Units must be celsius, fahrenheit or kelvin.",
        }
    try:
        temperature = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return {"ok": False, "error": "Temperature must be a finite number."}
    if not temperature.is_finite():
        return {"ok": False, "error": "Temperature must be a finite number."}

    to_celsius = {
        "celsius": lambda number: number,
        "fahrenheit": lambda number: (number - Decimal(32)) * Decimal(5) / Decimal(9),
        "kelvin": lambda number: number - Decimal("273.15"),
    }
    from_celsius = {
        "celsius": lambda number: number,
        "fahrenheit": lambda number: number * Decimal(9) / Decimal(5) + Decimal(32),
        "kelvin": lambda number: number + Decimal("273.15"),
    }
    celsius = to_celsius[source](temperature)
    if celsius < Decimal("-273.15"):
        return {"ok": False, "error": "Temperature is below absolute zero."}
    converted = from_celsius[destination](celsius).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"ok": True, "value": float(converted), "unit": destination}


def calculate_discount(price: str, discount_percent: float) -> dict[str, str | bool]:
    """Calculate a monetary discount using decimal arithmetic.

    Args:
        price: Non-negative price expressed as a decimal string.
        discount_percent: Discount from 0 through 100, inclusive.

    Returns:
        Original price, discount amount and final price rounded to cents.
    """
    try:
        amount = Decimal(price)
        percentage = Decimal(str(discount_percent))
    except (InvalidOperation, ValueError):
        return {"ok": False, "error": "Price and discount must be valid numbers."}
    if not amount.is_finite() or not percentage.is_finite():
        return {"ok": False, "error": "Price and discount must be finite numbers."}
    if amount < 0:
        return {"ok": False, "error": "Price must not be negative."}
    if not Decimal(0) <= percentage <= Decimal(100):
        return {"ok": False, "error": "Discount must be between 0 and 100 percent."}
    discount = (amount * percentage / Decimal(100)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    final_price = (amount - discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "ok": True,
        "original_price": f"{amount.quantize(Decimal('0.01')):.2f}",
        "discount_amount": f"{discount:.2f}",
        "final_price": f"{final_price:.2f}",
    }


weather_tool = FunctionTool(lookup_weather)
temperature_tool = FunctionTool(convert_temperature)
discount_tool = FunctionTool(calculate_discount)

root_agent = Agent(
    name="practical_tools_assistant",
    model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
    instruction=(
        "Use the available tools for weather examples, temperature conversion and "
        "discount calculations. Be explicit that weather results are demonstration "
        "fixtures, not live observations. Never invent tool results."
    ),
    description="Demonstrates validated function tools and explicit tool error results.",
    tools=[weather_tool, temperature_tool, discount_tool],
)


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="function_tools_example",
        user_id="example-user",
    )
    runner = Runner(
        agent=root_agent,
        app_name="function_tools_example",
        session_service=session_service,
    )
    prompt = "Convert 22 Celsius to Fahrenheit and calculate 15% off a price of 49.99."
    message = types.Content(role="user", parts=[types.Part(text=prompt)])
    async for event in runner.run_async(
        user_id="example-user",
        session_id=session.id,
        new_message=message,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            print("".join(part.text or "" for part in event.content.parts))


if __name__ == "__main__":
    asyncio.run(main())
