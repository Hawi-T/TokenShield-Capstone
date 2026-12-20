"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, Building2, FlaskConical, Rocket } from "lucide-react";
import { BentoFeatures } from "@/components/marketing/BentoFeatures";

const AUDIENCES = [
  {
    title: "AI Startups",
    description:
      "Cut GPT/Claude/Gemini token spend by 60%+ on repetitive customer queries while keeping OpenAI SDK compatibility.",
    icon: Rocket,
    tag: "FinOps & Caching",
  },
  {
    title: "Fintech Engineering Teams",
    description:
      "Scrub emails, secret keys, and sensitive PII before upstream egress with OWASP LLM01/LLM06 guardrails and circuit breakers.",
    icon: Building2,
    tag: "Security & Failover",
  },
  {
    title: "University & Capstone Labs",
    description:
      "Run reproducible 200-thread concurrency tests and 1,000-prompt benchmarks locally on a 100% free open-source stack.",
    icon: FlaskConical,
    tag: "Zero-Cost Stack",
  },
];

export default function FeaturesPage() {
  const prefersReduced = useReducedMotion();

  return (
    <>
      <BentoFeatures />

      <section className="py-16 bg-transparent">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col gap-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="space-y-1.5">
              <span className="font-mono text-mono-sm uppercase text-success">Who It&apos;s For</span>
              <h2 className="font-headline text-2xl sm:text-3xl font-semibold text-on-surface">
                Designed for high-concurrency AI workloads
              </h2>
            </div>
            <Link
              href="/how-it-works"
              className="inline-flex items-center gap-1.5 font-label text-label-lg text-primary hover:underline"
            >
              <span>Inspect the 8-stage pipeline</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
            {AUDIENCES.map((item, idx) => {
              const Icon = item.icon;
              return (
                <motion.article
                  key={item.title}
                  initial={prefersReduced ? false : { opacity: 0, y: 14 }}
                  whileInView={prefersReduced ? undefined : { opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.2 }}
                  transition={{ duration: 0.3, delay: idx * 0.06 }}
                  className="bg-[#111114]/80 backdrop-blur-md border border-border rounded-md p-5 flex flex-col gap-3"
                >
                  <div className="flex items-center justify-between">
                    <div className="w-9 h-9 rounded bg-surface border border-border flex items-center justify-center text-primary">
                      <Icon className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <span className="font-mono text-mono-sm px-2.5 py-0.5 rounded-full bg-surface-elevated border border-border text-on-surface-muted">
                      {item.tag}
                    </span>
                  </div>
                  <h3 className="font-headline text-headline-md text-on-surface">{item.title}</h3>
                  <p className="font-body text-body-sm text-on-surface-muted leading-relaxed">
                    {item.description}
                  </p>
                </motion.article>
              );
            })}
          </div>
        </div>
      </section>
    </>
  );
}
