// Blog 03 — ADK for Go (updated for ADK Go v2.8.0).
// A real A2A example: expose a Gemini-backed specialist over JSON-RPC and
// connect to it through ADK's remote A2A agent.
//
// Run from this directory:
//
//	export GOOGLE_API_KEY="your-api-key"
//	go run ./03_multi_agent_a2a
package main

import (
	"context"
	"errors"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"time"

	"github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2asrv"
	"google.golang.org/genai"

	"google.golang.org/adk/v2/agent"
	"google.golang.org/adk/v2/agent/llmagent"
	"google.golang.org/adk/v2/agent/remoteagent/v2"
	"google.golang.org/adk/v2/cmd/launcher"
	"google.golang.org/adk/v2/cmd/launcher/full"
	"google.golang.org/adk/v2/model/gemini"
	"google.golang.org/adk/v2/runner"
	"google.golang.org/adk/v2/server/adka2a/v2"
	"google.golang.org/adk/v2/session"
	"google.golang.org/adk/v2/tool"
	"google.golang.org/adk/v2/tool/geminitool"
)

func newSpecialist(ctx context.Context, apiKey string) (agent.Agent, error) {
	model, err := gemini.NewModel(ctx, "gemini-flash-latest", &genai.ClientConfig{APIKey: apiKey})
	if err != nil {
		return nil, err
	}
	return llmagent.New(llmagent.Config{
		Name:        "research_specialist",
		Model:       model,
		Description: "A research specialist that answers questions using Google Search.",
		Instruction: "Research the user's question using Google Search. Separate sourced facts from uncertainty and provide concise source-aware answers.",
		Tools:       []tool.Tool{geminitool.GoogleSearch{}},
	})
}

func startSpecialistServer(ctx context.Context, apiKey string) (string, *http.Server, net.Listener, error) {
	specialist, err := newSpecialist(ctx, apiKey)
	if err != nil {
		return "", nil, nil, err
	}
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return "", nil, nil, err
	}
	baseURL := &url.URL{Scheme: "http", Host: listener.Addr().String()}
	const agentPath = "/invoke"
	card := &a2a.AgentCard{
		Name: specialist.Name(), Description: specialist.Description(),
		SupportedInterfaces: []*a2a.AgentInterface{{
			URL:             baseURL.JoinPath(agentPath).String(),
			ProtocolBinding: a2a.TransportProtocolJSONRPC,
			ProtocolVersion: a2a.Version,
		}},
		Version:            "1.0.0",
		DefaultInputModes:  []string{"text/plain"},
		DefaultOutputModes: []string{"text/plain"},
		Skills:             adka2a.BuildAgentSkills(specialist),
		Capabilities:       a2a.AgentCapabilities{Streaming: true},
	}
	mux := http.NewServeMux()
	mux.Handle(a2asrv.WellKnownAgentCardPath, a2asrv.NewStaticAgentCardHandler(card))
	executor := adka2a.NewExecutor(adka2a.ExecutorConfig{
		RunnerConfig: runner.Config{
			AppName: specialist.Name(), Agent: specialist, SessionService: session.InMemoryService(),
		},
	})
	mux.Handle(agentPath, a2asrv.NewJSONRPCHandler(a2asrv.NewHandler(executor)))
	server := &http.Server{Handler: mux, ReadHeaderTimeout: 5 * time.Second}
	go func() {
		if err := server.Serve(listener); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Printf("A2A server stopped unexpectedly: %v", err)
		}
	}()
	return baseURL.String(), server, listener, nil
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()

	apiKey := os.Getenv("GOOGLE_API_KEY")
	if apiKey == "" {
		log.Fatal("GOOGLE_API_KEY is required to run this model-backed example")
	}

	serverURL, server, _, err := startSpecialistServer(ctx, apiKey)
	if err != nil {
		log.Fatalf("start A2A specialist: %v", err)
	}
	defer func() {
		shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		if err := server.Shutdown(shutdownCtx); err != nil {
			log.Printf("shut down A2A server: %v", err)
		}
	}()

	remoteAgent, err := remoteagent.NewA2A(remoteagent.A2AConfig{
		Name:              "remote_research_specialist",
		AgentCardProvider: remoteagent.NewAgentCardProvider(serverURL),
	})
	if err != nil {
		log.Fatalf("create remote A2A agent: %v", err)
	}

	config := &launcher.Config{AgentLoader: agent.NewSingleLoader(remoteAgent)}
	l := full.NewLauncher()
	if err := l.Execute(ctx, config, os.Args[1:]); err != nil {
		log.Fatalf("run ADK: %v\n\n%s", err, l.CommandLineSyntax())
	}
}
