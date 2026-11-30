// Blog 03 — ADK for Go (updated for ADK Go v2.8.0).
// Agent with bounded, deterministic timezone tools.
//
// Run from this directory:
//
//	export GOOGLE_API_KEY="your-api-key"
//	go run ./02_custom_tool_agent
package main

import (
	"context"
	"fmt"
	"log"
	"os"
	"os/signal"
	"strings"
	"time"

	"google.golang.org/genai"

	"google.golang.org/adk/v2/agent"
	"google.golang.org/adk/v2/agent/llmagent"
	"google.golang.org/adk/v2/cmd/launcher"
	"google.golang.org/adk/v2/cmd/launcher/full"
	"google.golang.org/adk/v2/model/gemini"
	"google.golang.org/adk/v2/tool"
	"google.golang.org/adk/v2/tool/functiontool"
)

var cityTimezones = map[string]string{
	"berlin": "Europe/Berlin", "delhi": "Asia/Kolkata", "kolkata": "Asia/Kolkata",
	"london": "Europe/London", "mumbai": "Asia/Kolkata", "new york": "America/New_York",
	"sydney": "Australia/Sydney", "tokyo": "Asia/Tokyo",
}

type GetTimeInput struct {
	City string `json:"city" jsonschema:"City name, for example Tokyo or London"`
}

type GetTimeOutput struct {
	City        string `json:"city"`
	CurrentTime string `json:"current_time"`
	Timezone    string `json:"timezone"`
}

type TimeDiffInput struct {
	CityA string `json:"city_a" jsonschema:"First city name"`
	CityB string `json:"city_b" jsonschema:"Second city name"`
}

type TimeDiffOutput struct {
	CityA          string `json:"city_a"`
	CityB          string `json:"city_b"`
	DifferenceMins int    `json:"difference_minutes"`
	Description    string `json:"description"`
}

func locationForCity(city string) (string, *time.Location, error) {
	timezone, ok := cityTimezones[strings.ToLower(strings.TrimSpace(city))]
	if !ok {
		return "", nil, fmt.Errorf("unsupported city %q; supported cities: Berlin, Delhi, Kolkata, London, Mumbai, New York, Sydney and Tokyo", city)
	}
	location, err := time.LoadLocation(timezone)
	if err != nil {
		return "", nil, fmt.Errorf("load timezone %q: %w", timezone, err)
	}
	return timezone, location, nil
}

func currentTimeAt(city string, now time.Time) (GetTimeOutput, error) {
	timezone, location, err := locationForCity(city)
	if err != nil {
		return GetTimeOutput{}, err
	}
	return GetTimeOutput{
		City:        city,
		CurrentTime: now.In(location).Format("15:04:05 MST, Monday 2 January 2006"),
		Timezone:    timezone,
	}, nil
}

func timeDifferenceAt(cityA, cityB string, now time.Time) (TimeDiffOutput, error) {
	_, locationA, err := locationForCity(cityA)
	if err != nil {
		return TimeDiffOutput{}, err
	}
	_, locationB, err := locationForCity(cityB)
	if err != nil {
		return TimeDiffOutput{}, err
	}

	_, offsetA := now.In(locationA).Zone()
	_, offsetB := now.In(locationB).Zone()
	differenceMinutes := (offsetB - offsetA) / 60
	absoluteMinutes := differenceMinutes
	direction := "ahead of"
	if absoluteMinutes < 0 {
		absoluteMinutes = -absoluteMinutes
		direction = "behind"
	}
	description := fmt.Sprintf("%s is %d hours %d minutes %s %s",
		cityB, absoluteMinutes/60, absoluteMinutes%60, direction, cityA)

	return TimeDiffOutput{
		CityA: cityA, CityB: cityB,
		DifferenceMins: differenceMinutes,
		Description:    description,
	}, nil
}

func getCurrentTime(_ agent.Context, input GetTimeInput) (GetTimeOutput, error) {
	return currentTimeAt(input.City, time.Now())
}

func getTimeDifference(_ agent.Context, input TimeDiffInput) (TimeDiffOutput, error) {
	return timeDifferenceAt(input.CityA, input.CityB, time.Now())
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()

	apiKey := os.Getenv("GOOGLE_API_KEY")
	if apiKey == "" {
		log.Fatal("GOOGLE_API_KEY is required to run this model-backed example")
	}
	model, err := gemini.NewModel(ctx, "gemini-flash-latest", &genai.ClientConfig{APIKey: apiKey})
	if err != nil {
		log.Fatalf("create Gemini model: %v", err)
	}

	timeTool, err := functiontool.New(functiontool.Config{
		Name: "get_current_time", Description: "Returns the current local time for a supported city.",
	}, getCurrentTime)
	if err != nil {
		log.Fatalf("create current-time tool: %v", err)
	}
	diffTool, err := functiontool.New(functiontool.Config{
		Name: "get_time_difference", Description: "Returns the current UTC-offset difference between two supported cities in minutes.",
	}, getTimeDifference)
	if err != nil {
		log.Fatalf("create time-difference tool: %v", err)
	}

	rootAgent, err := llmagent.New(llmagent.Config{
		Name:        "time_assistant",
		Model:       model,
		Description: "A world clock assistant for a fixed set of supported cities.",
		Instruction: "You are a world clock assistant. Use the tools for current times and time differences. If a city is unsupported, explain the supported-city limitation rather than guessing.",
		Tools:       []tool.Tool{timeTool, diffTool},
	})
	if err != nil {
		log.Fatalf("create agent: %v", err)
	}

	config := &launcher.Config{AgentLoader: agent.NewSingleLoader(rootAgent)}
	l := full.NewLauncher()
	if err := l.Execute(ctx, config, os.Args[1:]); err != nil {
		log.Fatalf("run ADK: %v\n\n%s", err, l.CommandLineSyntax())
	}
}
