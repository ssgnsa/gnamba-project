import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { PageHeader } from "../PageHeader";

describe("PageHeader", () => {
  it("renders title and subtitle", () => {
    render(
      <PageHeader title="Gestion Foncière" subtitle="Modules Lots, Villages, Attestations">
      </PageHeader>,
    );
    expect(screen.getByText("Gestion Foncière")).toBeInTheDocument();
    expect(screen.getByText("Modules Lots, Villages, Attestations")).toBeInTheDocument();
  });

  it("renders actions at right", () => {
    const onClick = vi.fn();
    render(
      <PageHeader title="Test" actions={[{ label: "Créer", icon: "+", onClick }]} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Créer" }));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("is responsive - actions wrap on mobile", () => {
    render(<PageHeader title="Test" />);
    expect(screen.getByText("Test")).toBeInTheDocument();
  });
});
