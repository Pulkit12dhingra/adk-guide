package main

import (
	"testing"
	"time"
)

func TestCurrentTimeAtUsesRequestedTimezone(t *testing.T) {
	now := time.Date(2026, time.January, 15, 12, 0, 0, 0, time.UTC)
	got, err := currentTimeAt("Tokyo", now)
	if err != nil {
		t.Fatalf("currentTimeAt() error = %v", err)
	}
	if got.Timezone != "Asia/Tokyo" {
		t.Fatalf("timezone = %q, want Asia/Tokyo", got.Timezone)
	}
	if got.CurrentTime[:8] != "21:00:00" {
		t.Fatalf("local time = %q, want 21:00:00", got.CurrentTime)
	}
}

func TestTimeDifferenceIncludesHalfHourOffsets(t *testing.T) {
	now := time.Date(2026, time.January, 15, 12, 0, 0, 0, time.UTC)
	got, err := timeDifferenceAt("Kolkata", "London", now)
	if err != nil {
		t.Fatalf("timeDifferenceAt() error = %v", err)
	}
	if got.DifferenceMins != -330 {
		t.Fatalf("difference = %d minutes, want -330", got.DifferenceMins)
	}
}

func TestUnknownCityReturnsError(t *testing.T) {
	if _, err := currentTimeAt("Atlantis", time.Now()); err == nil {
		t.Fatal("currentTimeAt() expected unsupported-city error")
	}
}

func TestTimeDifferenceReflectsDaylightSavingTime(t *testing.T) {
	winter := time.Date(2026, time.January, 15, 12, 0, 0, 0, time.UTC)
	summer := time.Date(2026, time.July, 15, 12, 0, 0, 0, time.UTC)

	winterDifference, err := timeDifferenceAt("Kolkata", "London", winter)
	if err != nil {
		t.Fatalf("winter timeDifferenceAt() error = %v", err)
	}
	summerDifference, err := timeDifferenceAt("Kolkata", "London", summer)
	if err != nil {
		t.Fatalf("summer timeDifferenceAt() error = %v", err)
	}
	if winterDifference.DifferenceMins != -330 {
		t.Fatalf("winter difference = %d, want -330 minutes", winterDifference.DifferenceMins)
	}
	if summerDifference.DifferenceMins != -270 {
		t.Fatalf("summer difference = %d, want -270 minutes", summerDifference.DifferenceMins)
	}
}
