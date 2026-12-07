import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import PublicRealisations from "./PublicRealisations";
import type { SiteRealisationRow } from "../../types/api.generated/siteRealisationRow";

const { from: mockFrom } = vi.hoisted(() => ({ from: vi.fn() }));
vi.mock("../../data/tableClient", () => ({ default: { from: mockFrom } }));

const rows: SiteRealisationRow[] = [
  { id: "btp", titre: "Projet BTP", type_realisation: "btp" },
  { id: "immo", titre: "Projet immobilier", type_realisation: "immobilier" },
  { id: "foncier", titre: "Projet foncier", type_realisation: "foncier" },
  { id: "fournitures", titre: "Projet fournitures", type_realisation: "fournitures" },
  { id: "unknown", titre: "Catégorie inattendue", type_realisation: "chantier-aquatique" },
  { id: "missing", titre: "Catégorie absente", type_realisation: null },
];

beforeEach(() => {
  const secondOrder = vi.fn().mockResolvedValue({ data: rows, error: null });
  const firstOrder = vi.fn().mockReturnValue({ order: secondOrder });
  mockFrom.mockReturnValue({
    select: vi.fn().mockReturnValue({ order: firstOrder }),
  });
});

describe("PublicRealisations category normalization", () => {
  it("keeps known categories and renders unknown or missing categories neutrally", async () => {
    render(<PublicRealisations />);

    await waitFor(() => {
      expect(screen.getByText("Projet BTP")).toBeInTheDocument();
      expect(screen.getByText("Catégorie inattendue")).toBeInTheDocument();
      expect(screen.getByText("Catégorie absente")).toBeInTheDocument();
    });

    expect(screen.getAllByText("BTP")).toHaveLength(2); // filtre + réalisation BTP connue
    expect(screen.getByText("IMMOBILIER")).toBeInTheDocument();
    expect(screen.getByText("FONCIER")).toBeInTheDocument();
    expect(screen.getByText("FOURNITURES")).toBeInTheDocument();
    expect(screen.getAllByText("Autre")).toHaveLength(2);
    expect(screen.queryByText("CHANTIER-AQUATIQUE")).not.toBeInTheDocument();
    expect(document.querySelectorAll("svg.lucide-help-circle")).toHaveLength(2);
    for (const badge of screen.getAllByText("Autre")) {
      expect(badge).toHaveClass("bg-gray-100", "text-gray-700");
    }
  });
});
