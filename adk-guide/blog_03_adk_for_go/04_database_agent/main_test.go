package main

import (
	"reflect"
	"testing"
)

func TestConfiguredAllowedToolsRequiresExplicitAllowlist(t *testing.T) {
	if _, err := configuredAllowedTools(""); err == nil {
		t.Fatal("configuredAllowedTools() expected an error for an empty allowlist")
	}
	if _, err := configuredAllowedTools(" , , "); err == nil {
		t.Fatal("configuredAllowedTools() expected an error for blank entries")
	}
}

func TestConfiguredAllowedToolsTrimsAndDeduplicates(t *testing.T) {
	got, err := configuredAllowedTools("list_tables, describe_table, list_tables")
	if err != nil {
		t.Fatalf("configuredAllowedTools() error = %v", err)
	}
	want := []string{"list_tables", "describe_table"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("configuredAllowedTools() = %#v, want %#v", got, want)
	}
}
