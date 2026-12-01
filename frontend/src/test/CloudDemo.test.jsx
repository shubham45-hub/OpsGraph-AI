import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import CreateIncident from "../pages/CreateIncident";
import { incidentApi } from "../api/incidentApi";
import { useDemoScenarios } from "../hooks/useDemoScenarios";

vi.mock("../api/incidentApi", () => ({ incidentApi: { create: vi.fn() } }));
vi.mock("../hooks/useDemoScenarios", () => ({ useDemoScenarios: vi.fn() }));

beforeEach(() => {
  vi.clearAllMocks();
  incidentApi.create.mockResolvedValue({ data: { incident_id: "INC-fixture" } });
});

function renderCreate() {
  render(
    <MemoryRouter initialEntries={["/incidents/new"]}>
      <Routes>
        <Route path="/incidents/new" element={<CreateIncident />} />
        <Route path="/incidents/INC-fixture" element={<p>Fixture detail</p>} />
      </Routes>
    </MemoryRouter>
  );
}

test("cloud creation submits only the selected fixture", async () => {
  useDemoScenarios.mockReturnValue({
    cloudDemo: true,
    scenarios: [{ key: "pool", label: "Checkout pool", service_name: "demo-checkout", logs: "ERROR test" }]
  });
  renderCreate();
  expect(screen.queryByLabelText("Application Logs")).toBeNull();
  const submit = screen.getByRole("button", { name: "Create Incident" });
  expect(submit).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Synthetic incident"), { target: { value: "pool" } });
  fireEvent.click(submit);
  expect(await screen.findByText("Fixture detail")).toBeInTheDocument();
  expect(incidentApi.create).toHaveBeenCalledWith({ service_name: "demo-checkout", logs: "ERROR test" });
});

test("the local form still accepts user-entered logs", async () => {
  useDemoScenarios.mockReturnValue({ cloudDemo: false, scenarios: [] });
  renderCreate();
  fireEvent.change(screen.getByLabelText("Service Name"), { target: { value: "local-api" } });
  fireEvent.change(screen.getByLabelText("Application Logs"), { target: { value: "WARN sample" } });
  fireEvent.click(screen.getByRole("button", { name: "Create Incident" }));
  await waitFor(() => expect(incidentApi.create).toHaveBeenCalledWith({
    service_name: "local-api", logs: "WARN sample"
  }));
});
