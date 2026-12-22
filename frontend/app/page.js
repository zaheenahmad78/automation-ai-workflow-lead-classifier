"use client";

import { useState, useEffect } from "react";

export default function Home() {
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const API_URL =
      process.env.NEXT_PUBLIC_API_URL ||
      "https://automation-ai-workflow-lead-classifier.onrender.com";
    const API_KEY = process.env.NEXT_PUBLIC_ADMIN_API_KEY || "dev-secret";

    fetch(`${API_URL}/api/v1/leads/`, {
      headers: {
        "x-api-key": API_KEY,
      },
    })
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to fetch leads (${res.status})`);
        return res.json();
      })
      .then((data) => {
        setLeads(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, []);

  return (
    <main style={{ padding: "2rem" }}>
      <h1 style={{ fontSize: "2rem", fontWeight: "bold", marginBottom: "1.5rem" }}>
        Lead Dashboard
      </h1>

      {loading && <p>Loading leads...</p>}
      {error && <p style={{ color: "red" }}>Error: {error}</p>}

      {!loading && !error && (
        <div style={{ display: "grid", gap: "1rem" }}>
          {leads.length === 0 ? (
            <p>No leads found. Create one via the API!</p>
          ) : (
            leads.map((lead) => (
              <div
                key={lead.id}
                style={{
                  backgroundColor: "white",
                  padding: "1rem",
                  borderRadius: "8px",
                  boxShadow: "0 2px 4px rgba(0,0,0,0.1)",
                }}
              >
                <h2 style={{ fontSize: "1.2rem", fontWeight: "bold" }}>
                  {lead.name} ({lead.email})
                </h2>
                <p style={{ color: "#4b5563" }}>Source: {lead.source}</p>
                <p style={{ marginTop: "0.5rem" }}>
                  <strong>Category:</strong>{" "}
                  <span
                    style={{
                      backgroundColor:
                        lead.category === "Hot"
                          ? "#fecaca"
                          : lead.category === "Warm"
                          ? "#fef08a"
                          : "#bfdbfe",
                      padding: "2px 8px",
                      borderRadius: "4px",
                    }}
                  >
                    {lead.category}
                  </span>
                </p>
                <p style={{ marginTop: "0.5rem" }}>
                  <strong>Confidence:</strong>{" "}
                  {lead.confidence !== null && lead.confidence !== undefined
                    ? `${Math.round(lead.confidence * 100)}%`
                    : "N/A"}{" "}
                  | <strong>Review:</strong> {lead.review_status || "auto"}
                  {lead.needs_review ? " (Pending human review)" : ""}
                </p>
                <p style={{ marginTop: "0.5rem", fontStyle: "italic" }}>
                  Reply: {lead.reply}
                </p>
              </div>
            ))
          )}
        </div>
      )}
    </main>
  );
}