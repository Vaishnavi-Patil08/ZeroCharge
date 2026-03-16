"use client";

import { useState } from "react";
import {
  Shield,
  Mail,
  Activity,
  CheckCircle,
  Loader2,
  DollarSign,
  AlertCircle,
} from "lucide-react";

interface ParsedData {
  vendor_name: string;
  monthly_cost: number;
  cancellation_url: string;
  trial_end_date: string;
  days_until_cancellation: number; // 0 = expires today → trigger agent
}

export default function Home() {
  const [emailText, setEmailText] = useState("");
  const [parsedData, setParsedData] = useState<ParsedData | null>(null);
  const [isParsing, setIsParsing] = useState(false);
  const [isExhuming, setIsExhuming] = useState(false);
  const [exhumeStatus, setExhumeStatus] = useState<"idle" | "success" | "error">("idle");
  const [totalMoneySaved, setTotalMoneySaved] = useState(0);

  // ---------------------------------------------------------------------------
  // Flip the UI to "Exhumed" and add to money saved
  // ---------------------------------------------------------------------------
  const applySavings = (amount: number) => {
    setTotalMoneySaved((prev) => prev + amount);
    setExhumeStatus("success");
    setIsExhuming(false);
  };

  // ---------------------------------------------------------------------------
  // Step 1 — Parse email
  // ---------------------------------------------------------------------------
  const handleParseEmail = async () => {
    if (!emailText.trim()) return;

    setIsParsing(true);
    setParsedData(null);
    setExhumeStatus("idle");

    try {
      const response = await fetch("http://127.0.0.1:8000/api/parse-email", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ raw_email_text: emailText }),
      });

      if (!response.ok) throw new Error(`Parse failed: ${response.status}`);

      const data: ParsedData = await response.json();
      setParsedData(data);
      setIsParsing(false);

      // Step 2 — If trial expires today, orchestrate cancellation from the frontend
      if (data.days_until_cancellation === 0) {
        triggerExhumation(data);
      }
    } catch (error) {
      console.error("Parse Error:", error);
      setIsParsing(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Step 2 — Call /api/exhume (waits the full ~20s for the agent to finish)
  // ---------------------------------------------------------------------------
  const triggerExhumation = (data: ParsedData) => {
    setIsExhuming(true);

    // 5-second cosmetic delay so the presenter can narrate before the browser opens
    setTimeout(async () => {
      try {
        // 60-second abort timeout — the Nova Act agent takes ~20s
        const controller = new AbortController();
        const abortTimer = setTimeout(() => controller.abort(), 60_000);

        const exhumeRes = await fetch("http://127.0.0.1:8000/api/exhume", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ target_url: data.cancellation_url }),
          signal: controller.signal,
        });
        clearTimeout(abortTimer);

        // Always parse the body — the status field is the source of truth,
        // not the HTTP status code (teardown noise can produce non-200 even on success)
        const exhumeData = await exhumeRes.json();
        console.log("Exhume response:", exhumeData);

        if (exhumeData.status === "success") {
          applySavings(data.monthly_cost);
        } else {
          console.warn("Agent returned error:", exhumeData.message ?? exhumeData.detail);
          setExhumeStatus("error");
          setIsExhuming(false);
        }
      } catch (error) {
        console.error("Exhume Fetch Error:", error);
        setExhumeStatus("error");
        setIsExhuming(false);
      }
    }, 5000);
  };

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------
  return (
    <div className="min-h-screen bg-slate-950 text-slate-50 font-sans selection:bg-emerald-500/30">
      {/* Nav */}
      <nav className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-emerald-500/10 p-2 rounded-lg border border-emerald-500/20">
              <Shield className="w-5 h-5 text-emerald-400" />
            </div>
            <h1 className="text-xl font-semibold tracking-tight">
              ZeroCharge{" "}
              {/* <span className="text-slate-500 font-normal">// Agentic Exhumation</span> */}
            </h1>
          </div>
        </div>
      </nav>

      {/* Main */}
      <main className="max-w-6xl mx-auto px-6 py-12">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-10">
          {/* Left — Email input */}
          <div className="md:col-span-5 space-y-6">
            <h2 className="text-2xl font-medium flex items-center gap-2 mb-2">
              <Mail className="w-5 h-5 text-slate-400" /> Email Ingestion
            </h2>
            <textarea
              className="w-full h-80 bg-slate-900 border border-slate-800 rounded-xl p-4 text-sm text-slate-300 focus:outline-none focus:border-emerald-500/50 transition-all resize-none font-mono"
              placeholder="Paste 'Welcome to your free trial' email here..."
              value={emailText}
              onChange={(e) => setEmailText(e.target.value)}
            />
            <button
              onClick={handleParseEmail}
              disabled={isParsing || isExhuming}
              className="w-full bg-slate-100 hover:bg-white text-slate-900 font-medium py-3 px-4 rounded-xl transition-all disabled:opacity-50 flex items-center justify-center gap-2"
            >
              {isParsing ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                "Parse & Analyze Email"
              )}
            </button>
          </div>

          {/* Right — Status + savings */}
          <div className="md:col-span-7 space-y-8">
            {/* Money saved counter */}
            <div className="bg-gradient-to-br from-emerald-500/10 to-transparent border border-emerald-500/20 rounded-2xl p-6 flex items-center gap-6 shadow-2xl shadow-emerald-900/10">
              <div className="bg-emerald-500/20 p-4 rounded-xl">
                <DollarSign className="w-8 h-8 text-emerald-400" />
              </div>
              <div>
                <p className="text-slate-400 text-sm font-medium uppercase tracking-wider mb-1">
                  Total Money Saved
                </p>
                <p className="text-4xl font-bold text-emerald-400">
                  ${totalMoneySaved.toFixed(2)}
                </p>
              </div>
            </div>

            {/* Activity feed */}
            <div className="space-y-4">
              <h3 className="text-lg font-medium flex items-center gap-2 mb-4 border-b border-slate-800 pb-3">
                <Activity className="w-5 h-5 text-slate-400" /> Monitoring Activity
              </h3>

              {parsedData && (
                <div
                  className={`rounded-xl border p-6 transition-all duration-700 ${
                    exhumeStatus === "success"
                      ? "bg-emerald-950/30 border-emerald-500/50 shadow-emerald-900/20"
                      : "bg-slate-900 border-slate-800"
                  }`}
                >
                  {/* Vendor header */}
                  <div className="flex justify-between items-start mb-6">
                    <div>
                      <h4 className="text-xl font-semibold text-white">
                        {parsedData.vendor_name}
                      </h4>
                      <p className="text-slate-400 text-sm mt-1">
                        Cost: ${parsedData.monthly_cost.toFixed(2)} / month
                      </p>
                    </div>

                    {exhumeStatus === "success" ? (
                      <span className="bg-emerald-500/10 text-emerald-400 px-3 py-1 rounded-full text-xs border border-emerald-500/20 flex items-center gap-1">
                        <CheckCircle className="w-3.5 h-3.5" /> Exhumed
                      </span>
                    ) : (
                      <span className="bg-amber-500/10 text-amber-400 px-3 py-1 rounded-full text-xs border border-amber-500/20">
                        {parsedData.days_until_cancellation === 0
                          ? "Expires Today"
                          : `${parsedData.days_until_cancellation}d remaining`}
                      </span>
                    )}
                  </div>

                  {/* Agent status strip */}
                  {isExhuming ? (
                    <div className="bg-amber-500/10 border border-amber-500/30 rounded-lg p-4 flex items-center gap-3 animate-pulse">
                      <Loader2 className="w-5 h-5 text-amber-400 animate-spin" />
                      <p className="text-amber-300 text-sm font-medium">
                        Agent navigating UI to cancel…
                      </p>
                    </div>
                  ) : exhumeStatus === "success" ? (
                    <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-lg p-4">
                      <p className="text-emerald-300 text-sm">
                        Successfully Cancelled. No charges will be incurred.
                      </p>
                    </div>
                  ) : exhumeStatus === "error" ? (
                    <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-4 flex items-center gap-3">
                      <AlertCircle className="w-5 h-5 text-red-400" />
                      <p className="text-red-300 text-sm">
                        Communication error. Check terminal logs.
                      </p>
                    </div>
                  ) : null}
                </div>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}