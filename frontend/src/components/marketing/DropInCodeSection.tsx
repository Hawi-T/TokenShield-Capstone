"use client";

import { useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { Check, Copy, Terminal } from "lucide-react";

type CodeLang = "python" | "node" | "curl";

const CODE_EXAMPLES: Record<CodeLang, { label: string; snippet: string }> = {
  python: {
    label: "Python (OpenAI SDK)",
    snippet: `from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",  # <- Swap 1 line to enable TokenShield
    api_key="ts_live_9f4a8e21c07b4a929e31f84b",
)

resp = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "How do I open a Stripe billing portal?"}],
    extra_body={"session_id": "agent-session-42"},
)
print(resp.tokenshield_meta)  # cache_tier="semantic", saved_usd=0.0042`,
  },
  node: {
    label: "Node.js / TypeScript",
    snippet: `import OpenAI from "openai";

const client = new OpenAI({
  baseURL: "http://localhost:8000/v1", // <- Drop-in TokenShield gateway
  apiKey: process.env.TOKENSHIELD_API_KEY, // ts_live_...
});

const completion = await client.chat.completions.create({
  model: "gpt-4o-mini",
  messages: [{ role: "user", content: "Verify HMAC SHA-256 webhook signature" }],
});

console.log(completion.choices[0].message.content);`,
  },
  curl: {
    label: "cURL",
    snippet: `curl -X POST http://localhost:8000/v1/chat/completions \\
  -H "Authorization: Bearer ts_live_9f4a8e21c07b4a929e31f84b" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "gpt-4o-mini",
    "session_id": "s-8842a1",
    "messages": [
      { "role": "user", "content": "How do I open a Stripe billing portal?" }
    ]
  }'`,
  },
};

export function DropInCodeSection() {
  const prefersReduced = useReducedMotion();
  const [lang, setLang] = useState<CodeLang>("python");
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(CODE_EXAMPLES[lang].snippet);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <section id="docs" className="py-20 bg-surface/50 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 16 }}
          whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.2 }}
          transition={{ duration: 0.4 }}
          className="lg:col-span-5 space-y-4"
        >
          <span className="font-mono text-mono-sm uppercase text-success">
            1-Line Drop-In Integration
          </span>
          <h2 className="font-headline text-3xl sm:text-4xl font-semibold tracking-tight text-on-surface">
            Zero SDK lock-in. Keep your OpenAI client.
          </h2>
          <p className="font-body text-body-md text-on-surface-muted leading-relaxed">
            Point your existing OpenAI-compatible client <code className="font-mono text-mono-sm text-primary">base_url</code> to{" "}
            <code className="font-mono text-mono-sm text-on-surface">http://localhost:8000/v1</code> and authenticate with your salted{" "}
            <code className="font-mono text-mono-sm text-success">ts_live_...</code> key.
          </p>
          <ul className="space-y-2 pt-2 font-mono text-mono-sm text-on-surface-muted">
            <li className="flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-success" aria-hidden="true" />
              Returns standard OpenAI response + <span className="text-on-surface">tokenshield_meta</span>
            </li>
            <li className="flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-primary" aria-hidden="true" />
              Optional <span className="text-on-surface">session_id</span> enables loop breaker
            </li>
          </ul>
        </motion.div>

        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 18 }}
          whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.2 }}
          transition={{ duration: 0.45 }}
          className="lg:col-span-7 bg-canvas border border-border rounded-lg overflow-hidden shadow-2xl"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 bg-surface border-b border-border">
            <div className="flex items-center gap-2">
              <Terminal className="w-4 h-4 text-primary" aria-hidden="true" />
              <div role="tablist" aria-label="SDK Language" className="flex items-center gap-1">
                {(Object.keys(CODE_EXAMPLES) as CodeLang[]).map((key) => {
                  const selected = lang === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      role="tab"
                      aria-selected={selected}
                      onClick={() => setLang(key)}
                      className={`px-2.5 py-1 rounded font-mono text-mono-sm transition-colors ${
                        selected
                          ? "bg-surface-elevated border border-border text-on-surface"
                          : "text-on-surface-muted hover:text-on-surface"
                      }`}
                    >
                      {key === "python" ? "Python" : key === "node" ? "Node.js" : "cURL"}
                    </button>
                  );
                })}
              </div>
            </div>

            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-surface-elevated border border-border font-label text-label-sm text-on-surface hover:bg-surface transition-colors"
            >
              {copied ? (
                <Check className="w-3.5 h-3.5 text-success" aria-hidden="true" />
              ) : (
                <Copy className="w-3.5 h-3.5" aria-hidden="true" />
              )}
              <span>{copied ? "Copied" : "Copy"}</span>
            </button>
          </div>

          <pre className="p-4 sm:p-5 font-mono text-mono-sm text-on-surface overflow-x-auto leading-relaxed">
            <code>{CODE_EXAMPLES[lang].snippet}</code>
          </pre>
        </motion.div>
      </div>
    </section>
  );
}
