# Java ADK example — Hello Time Agent

**Original article:** Google I/O 2025
**Compatibility checked:** November 30, 2026
**SDK:** com.google.adk:google-adk:1.15.0
**Runtime:** Java 17 or later
**Build:** Maven Wrapper with Maven 3.9.11

This folder now contains a standalone Maven project for the Java example. It is independent of the Python samples in the same historical blog folder.

## Prerequisites

- JDK 17 or later
- Network access on first build so Maven Wrapper can download Maven and Maven can resolve dependencies
- Google Gen AI API key only when running the model-backed agent

No global Maven installation is required.

## Build and test

From this directory:

    ./mvnw -B clean verify

The build compiles the agent and runs deterministic JUnit tests. Tests do not require credentials, a model call, a database, or external services.

## Run the agent

    export GOOGLE_API_KEY="your-api-key"
    ./mvnw -B exec:java

You can supply a prompt after the Maven goal:

    ./mvnw -B exec:java -Dexec.args="What time is it in London?"

The sample uses ADK's InMemoryRunner, an in-memory session, a typed FunctionTool, and the current Gemini model interface.

## Tool behaviour and boundaries

- Supported cities are explicitly allowlisted in the tool.
- City matching is case-insensitive and trims surrounding whitespace.
- Unknown or blank cities return a structured error; they are never silently treated as UTC.
- ZoneId applies daylight-saving rules for the selected city.
- The sample is an in-memory local demonstration, not a persistent multi-user service.
- Model-backed execution is deliberately excluded from CI.

## Project layout

- pom.xml — pinned ADK/JUnit dependencies and Java 17 compiler target
- mvnw, .mvn/wrapper/ — reproducible Maven Wrapper
- src/main/java/com/example/adk/HelloTimeAgent.java — ADK agent and timezone tool
- src/test/java/com/example/adk/HelloTimeAgentTest.java — offline tool tests

## Upstream references

- https://adk.dev/get-started/java/
- https://github.com/google/adk-java/releases/tag/v1.15.0
- https://github.com/google/adk-java
