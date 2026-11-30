package com.example.adk;

import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class HelloTimeAgentTest {
    @Test
    void resolvesSupportedCitiesCaseInsensitively() {
        assertEquals("Europe/London", HelloTimeAgent.timezoneForCity("London").orElseThrow());
        assertEquals("Asia/Kolkata", HelloTimeAgent.timezoneForCity("  MUMBAI ").orElseThrow());
    }

    @Test
    void rejectsUnknownAndBlankCitiesInsteadOfUsingUtc() {
        assertTrue(HelloTimeAgent.timezoneForCity("Atlantis").isEmpty());
        assertTrue(HelloTimeAgent.timezoneForCity(" ").isEmpty());
        assertTrue(HelloTimeAgent.timezoneForCity(null).isEmpty());
    }

    @Test
    void toolReturnsStructuredSuccessForSupportedCity() {
        Map<String, String> result = HelloTimeAgent.currentTime("Tokyo");
        assertEquals("success", result.get("status"));
        assertEquals("Asia/Tokyo", result.get("timezone"));
        assertNotNull(result.get("current_time"));
        assertFalse(result.get("current_time").isBlank());
    }

    @Test
    void formatsTimeUsingTheCityTimezoneAndDaylightSavingRules() {
        Map<String, String> summer = HelloTimeAgent.currentTimeAt(
                "London", Instant.parse("2026-07-15T12:00:00Z"));
        Map<String, String> winter = HelloTimeAgent.currentTimeAt(
                "London", Instant.parse("2026-01-15T12:00:00Z"));

        assertTrue(summer.get("current_time").startsWith("13:00:00 BST"));
        assertTrue(winter.get("current_time").startsWith("12:00:00 GMT"));
    }

    @Test
    void toolReturnsExplicitErrorForUnsupportedCity() {
        Map<String, String> result = HelloTimeAgent.currentTime("Atlantis");
        assertEquals("error", result.get("status"));
        assertTrue(result.get("message").contains("Unsupported city"));
        assertFalse(result.containsKey("timezone"));
    }
}
