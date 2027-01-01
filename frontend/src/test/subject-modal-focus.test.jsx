import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { SubjectFormModal } from "../components/subjects/SubjectFormModal";

describe("Phase 8O.16 — GlassModal & SubjectFormModal Input Focus", () => {
  it("focuses Subject Name on open and preserves input focus across every keystroke with unstable onClose", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();

    render(
      <SubjectFormModal
        isOpen
        mode="create"
        initialSubject={null}
        onClose={() => onClose()}
        onSubmit={onSubmit}
      />
    );

    const nameInput = screen.getByLabelText(/Subject Name/i);
    const codeInput = screen.getByLabelText(/Subject Code/i);
    const semesterInput = screen.getByLabelText(/Semester/i);

    await waitFor(() => expect(document.activeElement).toBe(nameInput));

    for (const ch of "Computer Networks") {
      await user.type(nameInput, ch);
      expect(document.activeElement).toBe(nameInput);
    }
    expect(nameInput).toHaveValue("Computer Networks");

    await user.click(codeInput);
    for (const ch of "CS301") {
      await user.type(codeInput, ch);
      expect(document.activeElement).toBe(codeInput);
    }
    expect(codeInput).toHaveValue("CS301");

    await user.click(semesterInput);
    await user.type(semesterInput, "5");
    expect(document.activeElement).toBe(semesterInput);
    expect(semesterInput).toHaveValue("5");
  });

  it("preserves entered values on validation error and prevents duplicate submission", async () => {
    const user = userEvent.setup();
    let resolveSave;
    const onSubmit = vi.fn(
      () =>
        new Promise((resolve) => {
          resolveSave = resolve;
        })
    );

    render(
      <SubjectFormModal
        isOpen
        mode="create"
        initialSubject={null}
        onClose={vi.fn()}
        onSubmit={onSubmit}
      />
    );

    const nameInput = screen.getByLabelText(/Subject Name/i);
    await waitFor(() => expect(nameInput).toHaveFocus());

    const codeInput = screen.getByLabelText(/Subject Code/i);
    await user.type(codeInput, "CS301");
    await user.click(screen.getByRole("button", { name: /Create Subject/i }));
    expect(screen.getByText(/Subject name is required/i)).toBeInTheDocument();
    expect(codeInput).toHaveValue("CS301");

    await user.type(nameInput, "Computer Networks");
    const submitBtn = screen.getByRole("button", { name: /Create Subject/i });
    await user.click(submitBtn);
    await user.click(submitBtn);
    expect(onSubmit).toHaveBeenCalledTimes(1);
    resolveSave();
  });
});
