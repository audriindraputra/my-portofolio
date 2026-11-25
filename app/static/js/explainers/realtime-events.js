// The event-driven architecture explainer: scenario tabs over the diagram.
import { initScenarios } from "./scenarios.js";

// Where the failure scenario breaks: drawn in the alert colour.
const FAILED = { failure: ["n-ds", "e-go-ds", "w-spam"] };

document.querySelectorAll("[data-explainer]").forEach((root) => initScenarios(root, { failed: FAILED }));
