import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";

function StatusBadge({ status }) {
    return <span>{status}</span>;
}

describe("StatusBadge", () => {

    it("displays incident status", () => {

        render(
            <StatusBadge status="INVESTIGATING" />
        );

        expect(
            screen.getByText("INVESTIGATING")
        ).toBeInTheDocument();

    });

});