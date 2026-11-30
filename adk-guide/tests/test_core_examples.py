"""Offline tests for the ADK fundamentals and function-tool examples."""

import pytest
from google.adk.tools import FunctionTool

from examples.fundamentals.agent_basics import root_agent as basic_agent
from examples.structured_output.structured_output_agent import (
    SupportTriage,
)
from examples.structured_output.structured_output_agent import (
    root_agent as structured_agent,
)
from examples.tools.function_tools import (
    calculate_discount,
    convert_temperature,
    lookup_weather,
)
from examples.tools.function_tools import (
    root_agent as tools_agent,
)


@pytest.mark.parametrize(
    ("city", "expected"),
    [
        (
            "London",
            {
                "ok": True,
                "city": "London",
                "temperature": "15°C",
                "condition": "Cloudy",
                "humidity": "78%",
            },
        ),
        (
            "  NEW   YORK ",
            {
                "ok": True,
                "city": "New York",
                "temperature": "18°C",
                "condition": "Partly cloudy",
                "humidity": "62%",
            },
        ),
    ],
)
def test_lookup_weather_returns_normalized_fixture_data(city: str, expected: dict) -> None:
    assert lookup_weather(city) == expected


@pytest.mark.parametrize("city", ["", "   ", "Paris"])
def test_lookup_weather_returns_actionable_error_for_unknown_city(city: str) -> None:
    result = lookup_weather(city)
    assert result["ok"] is False
    assert result["error"]


@pytest.mark.parametrize(
    ("value", "source", "destination", "expected"),
    [
        (0, "celsius", "fahrenheit", 32.0),
        (100, "celsius", "fahrenheit", 212.0),
        (32, "fahrenheit", "celsius", 0.0),
        (273.15, "kelvin", "celsius", 0.0),
        (0, "celsius", "kelvin", 273.15),
    ],
)
def test_convert_temperature(value: float, source: str, destination: str, expected: float) -> None:
    result = convert_temperature(value, source, destination)
    assert result == {"ok": True, "value": expected, "unit": destination}


@pytest.mark.parametrize(
    ("value", "source", "destination"),
    [
        (-273.16, "celsius", "kelvin"),
        (-1, "kelvin", "celsius"),
        (float("nan"), "celsius", "kelvin"),
        (float("inf"), "celsius", "kelvin"),
    ],
)
def test_convert_temperature_rejects_invalid_physical_or_non_finite_values(
    value: float, source: str, destination: str
) -> None:
    result = convert_temperature(value, source, destination)
    assert result["ok"] is False


def test_convert_temperature_rejects_unknown_units() -> None:
    result = convert_temperature(12, "rankine", "celsius")
    assert result["ok"] is False
    assert "Units must be" in result["error"]


@pytest.mark.parametrize(
    ("price", "percent", "expected"),
    [
        (
            "49.99",
            15,
            {
                "ok": True,
                "original_price": "49.99",
                "discount_amount": "7.50",
                "final_price": "42.49",
            },
        ),
        (
            "100",
            100,
            {
                "ok": True,
                "original_price": "100.00",
                "discount_amount": "100.00",
                "final_price": "0.00",
            },
        ),
        (
            "12.50",
            0,
            {
                "ok": True,
                "original_price": "12.50",
                "discount_amount": "0.00",
                "final_price": "12.50",
            },
        ),
    ],
)
def test_calculate_discount_uses_decimal_money_arithmetic(
    price: str, percent: float, expected: dict
) -> None:
    assert calculate_discount(price, percent) == expected


@pytest.mark.parametrize(
    ("price", "percent"), [("-1", 10), ("10", -1), ("10", 101), ("NaN", 10), ("abc", 10)]
)
def test_calculate_discount_rejects_invalid_inputs(price: str, percent: float) -> None:
    assert calculate_discount(price, percent)["ok"] is False


def test_function_tools_are_explicit_adk_tools() -> None:
    assert all(isinstance(tool, FunctionTool) for tool in tools_agent.tools)
    assert {tool.name for tool in tools_agent.tools} == {
        "lookup_weather",
        "convert_temperature",
        "calculate_discount",
    }


def test_agent_examples_construct_without_network_access() -> None:
    assert basic_agent.name == "helpful_assistant"
    assert tools_agent.name == "practical_tools_assistant"
    assert structured_agent.name == "support_triage"
    assert structured_agent.output_schema is SupportTriage


def test_structured_output_schema_rejects_invalid_classification() -> None:
    result = SupportTriage(
        category="billing",
        priority="urgent",
        summary="Duplicate charge reported.",
        needs_human_review=True,
        suggested_next_step="Escalate to billing support.",
    )
    assert result.priority == "urgent"
    with pytest.raises(ValueError):
        SupportTriage(
            category="billing",
            priority="critical",
            summary="Duplicate charge reported.",
            needs_human_review=True,
            suggested_next_step="Escalate.",
        )
