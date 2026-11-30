package com.example.adk;

import com.google.adk.agents.LlmAgent;
import com.google.adk.events.Event;
import com.google.adk.runner.InMemoryRunner;
import com.google.adk.sessions.Session;
import com.google.adk.tools.Annotations.Schema;
import com.google.adk.tools.FunctionTool;
import com.google.genai.types.Content;
import com.google.genai.types.Part;
import io.reactivex.rxjava3.core.Flowable;

import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

/** A minimal ADK Java agent with a deterministic, bounded timezone tool. */
public final class HelloTimeAgent {
    private static final String APP_NAME = "hello-time-app";
    private static final String USER_ID = "hello-time-user";
    private static final DateTimeFormatter TIME_FORMAT =
            DateTimeFormatter.ofPattern("HH:mm:ss z, EEEE d MMMM yyyy", Locale.ENGLISH);

    private static final Map<String, String> CITY_TIMEZONES = Map.of(
            "berlin", "Europe/Berlin",
            "delhi", "Asia/Kolkata",
            "kolkata", "Asia/Kolkata",
            "london", "Europe/London",
            "mumbai", "Asia/Kolkata",
            "new york", "America/New_York",
            "paris", "Europe/Paris",
            "sydney", "Australia/Sydney",
            "tokyo", "Asia/Tokyo"
    );

    private HelloTimeAgent() {}

    /** Returns local time for a supported city; unknown cities are not mapped to UTC. */
    public static Map<String, String> currentTime(String city) {
        return currentTimeAt(city, Instant.now());
    }

    static Map<String, String> currentTimeAt(String city, Instant instant) {
        Optional<String> timezone = timezoneForCity(city);
        if (timezone.isEmpty()) {
            return Map.of(
                    "status", "error",
                    "city", city == null ? "" : city,
                    "message", "Unsupported city. Supported cities: Berlin, Delhi, Kolkata, London, Mumbai, New York, Paris, Sydney and Tokyo."
            );
        }
        ZonedDateTime now = ZonedDateTime.ofInstant(instant, ZoneId.of(timezone.get()));
        return Map.of(
                "status", "success",
                "city", city.trim(),
                "timezone", timezone.get(),
                "current_time", now.format(TIME_FORMAT)
        );
    }

    static Optional<String> timezoneForCity(String city) {
        if (city == null || city.isBlank()) {
            return Optional.empty();
        }
        return Optional.ofNullable(CITY_TIMEZONES.get(city.trim().toLowerCase(Locale.ROOT)));
    }

    private static LlmAgent buildAgent() throws Exception {
        FunctionTool timeTool = FunctionTool.create(
                HelloTimeAgent.class.getMethod("getCurrentTime", String.class)
        );
        return LlmAgent.builder()
                .name("hello-time-agent")
                .model("gemini-flash-latest")
                .description("An assistant that reports the current time in a supported city.")
                .instruction(
                        "You are a helpful time assistant. Always call getCurrentTime for a city time "
                                + "question. If the tool reports an unsupported city, explain that limitation "
                                + "and do not invent a timezone or time."
                )
                .tools(timeTool)
                .build();
    }

    /** ADK function-tool entry point. */
    @Schema(description = "Gets the current local time for a supported city.")
    public static Map<String, String> getCurrentTime(
            @Schema(name = "city", description = "Supported city name, for example London or Tokyo.")
            String city) {
        return currentTime(city);
    }

    public static void main(String[] args) throws Exception {
        if (System.getenv("GOOGLE_API_KEY") == null || System.getenv("GOOGLE_API_KEY").isBlank()) {
            throw new IllegalStateException("Set GOOGLE_API_KEY before running the model-backed agent.");
        }
        LlmAgent agent = buildAgent();
        InMemoryRunner runner = new InMemoryRunner(agent, APP_NAME);
        Session session = runner.sessionService()
                .createSession(APP_NAME, USER_ID, Map.of(), UUID.randomUUID().toString())
                .blockingGet();

        String prompt = args.length == 0
                ? "What time is it in Tokyo right now?"
                : String.join(" ", args);
        Content userMessage = Content.fromParts(Part.fromText(prompt));
        Flowable<Event> events = runner.runAsync(USER_ID, session.id(), userMessage);
        for (Event event : events.blockingIterable()) {
            if (event.finalResponse()) {
                String response = event.stringifyContent();
                if (!response.isBlank()) {
                    System.out.println(response);
                }
            }
        }
    }
}
