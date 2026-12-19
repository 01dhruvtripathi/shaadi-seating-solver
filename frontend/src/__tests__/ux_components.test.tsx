import "./setup";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { DemoStoryBar } from "../components/DemoStoryBar";
import { GuestImportModal } from "../components/GuestImportModal";
import { GuestManagerModal } from "../components/GuestManagerModal";
import { GuidedTour } from "../components/GuidedTour";
import { HelpTooltip } from "../components/HelpTooltip";
import { SetupWizard } from "../components/SetupWizard";
import { ToastHost } from "../components/ToastHost";
import { WelcomeScreen } from "../components/WelcomeScreen";
import type { Guest, Table, Venue } from "../types";

const VENUE: Venue = {
  name: "Test Hall",
  width_m: 24,
  height_m: 18,
  aisle_x_min: 10.5,
  aisle_x_max: 13.5,
  fixtures: [{ id: "H1", type: "heater", x: 12, y: 6, enabled: true, label: "Heater 1" }],
};

const TABLES: Table[] = [
  { id: "T01", x: 9, y: 6, capacity: 10, accessible: true, near_aisle: true, warmth: 0.9, zone: "warm", label: "T01" },
  { id: "T02", x: 15, y: 6, capacity: 10, accessible: false, near_aisle: false, warmth: 0.1, zone: "neutral", label: "T02" },
];

const GUESTS: Guest[] = [
  { id: "G1", name: "Ramesh Chacha", family_id: "F1", age: 58, side: "groom", diet: "veg", feud_ids: [] },
  { id: "G2", name: "Suresh Mama", family_id: "F2", age: 54, side: "bride", diet: "jain", feud_ids: [] },
];

describe("Phase 3 UX components (9 components)", () => {
  it("WelcomeScreen renders two primary CTAs and AWS badges", async () => {
    const user = userEvent.setup();
    const onTryDemo = vi.fn();
    const onStartCustom = vi.fn();

    render(
      <WelcomeScreen
        open={true}
        lang="en"
        onTryDemo={onTryDemo}
        onStartCustom={onStartCustom}
        onDismiss={vi.fn()}
      />,
    );

    expect(screen.getByText(/Amplify/i)).toBeInTheDocument();
    expect(screen.getByText(/Step Functions/i)).toBeInTheDocument();
    expect(screen.getByText(/Lambda/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Try the demo wedding/i }));
    await user.click(screen.getByRole("button", { name: /Start with my guests/i }));
    expect(onTryDemo).toHaveBeenCalledTimes(1);
    expect(onStartCustom).toHaveBeenCalledTimes(1);
  });

  it("SetupWizard navigates 3 steps and calls onFinishAndSolve", async () => {
    const user = userEvent.setup();
    const onFinishAndSolve = vi.fn();
    const onOpenImport = vi.fn();

    render(
      <SetupWizard
        open={true}
        lang="en"
        initialGuests={GUESTS}
        initialTables={TABLES}
        initialVenue={VENUE}
        onClose={vi.fn()}
        onOpenImport={onOpenImport}
        onOpenGuestManager={vi.fn()}
        onFinishAndSolve={onFinishAndSolve}
      />,
    );

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Next/i }));
    await user.click(screen.getByRole("button", { name: /Import guests from CSV/i }));
    expect(onOpenImport).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: /Next/i }));
    await user.click(screen.getByRole("button", { name: /Seat them|Finish/i }));
    expect(onFinishAndSolve).toHaveBeenCalledTimes(1);
  });

  it("GuidedTour navigates steps and closes via Skip", async () => {
    const user = userEvent.setup();
    const onStepChange = vi.fn();
    const onClose = vi.fn();

    render(<GuidedTour open={true} lang="en" step={0} onStepChange={onStepChange} onClose={onClose} />);
    await user.click(screen.getByRole("button", { name: /Next/i }));
    expect(onStepChange).toHaveBeenCalledWith(1);
    await user.click(screen.getByRole("button", { name: /Skip/i }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("GuestImportModal loads 3-bad-rows sample, shows fix hints, and imports 5 valid rows", async () => {
    const user = userEvent.setup();
    const onImport = vi.fn();

    render(
      <GuestImportModal
        open={true}
        lang="en"
        existingGuests={[]}
        onClose={vi.fn()}
        onImport={onImport}
      />,
    );

    await user.click(screen.getByRole("button", { name: /Try CSV with 3 bad rows/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/3 rows skipped/i);
    await user.click(screen.getByRole("button", { name: /Import 5 valid rows/i }));
    expect(onImport).toHaveBeenCalledTimes(1);
    expect(onImport.mock.calls[0][0]).toHaveLength(5);
  });

  it("GuestManagerModal adds a guest and creates a Keep apart rule", async () => {
    const user = userEvent.setup();
    const onAddGuest = vi.fn();
    const onToggleKeepApart = vi.fn();

    render(
      <GuestManagerModal
        open={true}
        lang="en"
        guests={GUESTS}
        onClose={vi.fn()}
        onAddGuest={onAddGuest}
        onUpdateGuest={vi.fn()}
        onDeleteGuest={vi.fn()}
        onToggleKeepApart={onToggleKeepApart}
      />,
    );

    await user.type(screen.getByLabelText(/Full name/i), "Dadi Verma");
    await user.click(screen.getByRole("button", { name: /^Add guest$/i }));
    expect(onAddGuest).toHaveBeenCalledTimes(1);
    expect(onAddGuest.mock.calls[0][0].name).toBe("Dadi Verma");

    await user.click(screen.getByRole("tab", { name: /Keep apart/i }));
    await user.selectOptions(screen.getByLabelText(/Guest A/i), "G1");
    await user.selectOptions(screen.getByLabelText(/Guest B/i), "G2");
    await user.click(screen.getByRole("button", { name: /^Keep apart$/i }));
    expect(onToggleKeepApart).toHaveBeenCalledWith("G1", "G2");
  });

  it("ConfirmDialog renders alertdialog and invokes confirm/cancel", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    const onCancel = vi.fn();

    render(
      <ConfirmDialog
        open={true}
        lang="en"
        title="Reset hall?"
        message="This clears custom edits."
        confirmLabel="Reset"
        cancelLabel="Cancel"
        destructive={true}
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );

    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Reset" }));
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("DemoStoryBar supports Pause, Next, and Skip", async () => {
    const user = userEvent.setup();
    const onTogglePause = vi.fn();
    const onNext = vi.fn();
    const onSkip = vi.fn();

    render(
      <DemoStoryBar
        active={true}
        paused={false}
        stepIndex={1}
        totalSteps={5}
        caption="Inspecting an elder placed near a heater."
        lang="en"
        onTogglePause={onTogglePause}
        onNext={onNext}
        onPrev={vi.fn()}
        onSkip={onSkip}
      />,
    );

    expect(screen.getByText(/Inspecting an elder/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Pause/i }));
    await user.click(screen.getByRole("button", { name: /Next/i }));
    await user.click(screen.getByRole("button", { name: /Skip/i }));
    expect(onTogglePause).toHaveBeenCalledTimes(1);
    expect(onNext).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it("HelpTooltip toggles on click and closes on Escape", async () => {
    const user = userEvent.setup();
    render(<HelpTooltip text="Explains warm zone seats." label="Warmth help" />);
    const btn = screen.getByRole("button", { name: "Warmth help" });
    await user.click(btn);
    expect(screen.getByText("Explains warm zone seats.")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByText("Explains warm zone seats.")).toBeNull();
  });

  it("ToastHost renders aria-live messages and dismisses them", async () => {
    const user = userEvent.setup();
    const onDismiss = vi.fn();
    render(
      <ToastHost
        toasts={[{ id: "t1", message: "Link copied!", kind: "success" }]}
        onDismiss={onDismiss}
      />,
    );
    expect(screen.getByText("Link copied!")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Dismiss/i }));
    expect(onDismiss).toHaveBeenCalledWith("t1");
  });
});
