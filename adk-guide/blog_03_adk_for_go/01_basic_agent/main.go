// Blog 03 — ADK for Go (updated for ADK Go v2.8.0).
// Basic agent with Gemini and Google Search.
//
// Run from this directory:
//
//	export GOOGLE_API_KEY="your-api-key"
//	go run ./01_basic_agent
package main

import (
	"context"
	"log"
	"os"
	"os/signal"

	"google.golang.org/genai"

	"google.golang.org/adk/v2/agent"
	"google.golang.org/adk/v2/agent/llmagent"
	"google.golang.org/adk/v2/cmd/launcher"
	"google.golang.org/adk/v2/cmd/launcher/full"
	"google.golang.org/adk/v2/model/gemini"
	"google.golang.org/adk/v2/tool"
	"google.golang.org/adk/v2/tool/geminitool"
)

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

	rootAgent, err := llmagent.New(llmagent.Config{
		Name:        "search_assistant",
		Model:       model,
		Description: "An assistant that answers questions using Google Search.",
		Instruction: "You are a helpful assistant. Use Google Search when current or sourced information is needed. Be concise and cite sources when available.",
		Tools:       []tool.Tool{geminitool.GoogleSearch{}},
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
