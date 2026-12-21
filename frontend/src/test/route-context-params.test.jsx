import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { useRouteContextParams } from "../hooks/useRouteContextParams";

function Harness({ subjects }) {
  const [sid, setSid] = useState("");
  const [topic, setTopic] = useState("");
  useRouteContextParams({
    subjects,
    onApplySubject: (id) => setSid(id),
    onApplyTopic: (t) => setTopic(t),
  });
  return (
    <div>
      <span data-testid="sid">{sid}</span>
      <span data-testid="topic">{topic}</span>
      <button type="button" onClick={() => { setSid("2"); setTopic("Custom"); }}>
        Change manually
      </button>
    </div>
  );
}

describe("useRouteContextParams", () => {
  const subjects = [
    { id: 1, name: "Digital Electronics" },
    { id: 2, name: "Database Systems" },
  ];

  it("applies valid subject_id and URL-encoded topic once, preserving manual overrides", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard/adaptive?subject_id=1&topic=RAM%20-%20Static%20and%20Dynamic"]}>
        <Harness subjects={subjects} />
      </MemoryRouter>
    );
    expect(screen.getByTestId("sid")).toHaveTextContent("1");
    expect(screen.getByTestId("topic")).toHaveTextContent("RAM - Static and Dynamic");

    fireEvent.click(screen.getByRole("button", { name: /Change manually/i }));
    expect(screen.getByTestId("sid")).toHaveTextContent("2");
    expect(screen.getByTestId("topic")).toHaveTextContent("Custom");
  });

  it("ignores invalid/unauthorized subject_id safely", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard/mistakes?subject_id=999&topic=Deadlocks"]}>
        <Harness subjects={subjects} />
      </MemoryRouter>
    );
    expect(screen.getByTestId("sid")).toHaveTextContent("");
    expect(screen.getByTestId("topic")).toHaveTextContent("Deadlocks");
  });

  it("keeps empty state when no query parameters exist", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard/adaptive"]}>
        <Harness subjects={subjects} />
      </MemoryRouter>
    );
    expect(screen.getByTestId("sid")).toHaveTextContent("");
    expect(screen.getByTestId("topic")).toHaveTextContent("");
  });
});
