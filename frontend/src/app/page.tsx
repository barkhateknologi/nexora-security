"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { 
  Brain, Code2, Server, Shield, Search, Globe, 
  BarChart3, Share2, Database, Activity, Wrench, 
  Mic, Cloud, Puzzle, Zap, Bell, Settings,
  ChevronRight, LayoutDashboard, Bot
} from "lucide-react";

// ─── Types ────────────────────────────────────────────────────
interface Agent {
  id: string;
  name: string;
  icon: React.ElementType;
  color: string;
  description: string;
  status: "idle" | "running" | "error";
  tasksCompleted: number;
}

interface Metric {
  label: string;
  value: string;
  sub: string;
  color: string;
  fill: number;
}

// ─── Data ─────────────────────────────────────────────────────
const AGENTS: Agent[] = [
  { id: "commander",     name: "COMMANDER",    icon: Brain,     color: "#00d4ff", description: "Orchestration",   status: "idle",    tasksCompleted: 0 },
  { id: "coding",        name: "CODING",       icon: Code2,     color: "#00ff88", description: "Code generation",  status: "idle",    tasksCompleted: 0 },
  { id: "devops",        name: "DEVOPS",       icon: Server,    color: "#7b5ea7", description: "Infrastructure",   status: "idle",    tasksCompleted: 0 },
  { id: "cybersecurity", name: "CYBER SEC",    icon: Shield,    color: "#ff6b35", description: "Security",         status: "idle",    tasksCompleted: 0 },
  { id: "seo",           name: "SEO",          icon: Search,    color: "#ffd700", description: "Growth & rank",    status: "idle",    tasksCompleted: 0 },
  { id: "browser",       name: "BROWSER",      icon: Globe,     color: "#00d4ff", description: "Web automation",   status: "idle",    tasksCompleted: 0 },
  { id: "business",      name: "BUSINESS",     icon: BarChart3, color: "#00ff88", description: "Analytics",        status: "idle",    tasksCompleted: 0 },
  { id: "social",        name: "SOCIAL",       icon: Share2,    color: "#ff6b35", description: "Social media",     status: "idle",    tasksCompleted: 0 },
  { id: "memory",        name: "MEMORY",       icon: Database,  color: "#7b5ea7", description: "Knowledge",        status: "idle",    tasksCompleted: 0 },
  { id: "monitoring",    name: "MONITORING",   icon: Activity,  color: "#ffd700", description: "Observability",    status: "idle",    tasksCompleted: 0 },
  { id: "selfrepair",    name: "SELF-REPAIR",  icon: Wrench,    color: "#00ff88", description: "Auto-healing",     status: "idle",    tasksCompleted: 0 },
  { id: "voice",         name: "VOICE",        icon: Mic,       color: "#00d4ff", description: "Speech NLP",       status: "idle",    tasksCompleted: 0 },
];

const METRICS: Metric[] = [
  { label: "ACTIVE AGENTS",   value: "12",   sub: "Multi-agent network",   color: "#00d4ff", fill: 100 },
  { label: "PLUGIN ECOSYSTEM", value: "∞",   sub: "Open SDK · extensible", color: "#00ff88", fill: 80  },
  { label: "CLOUD MODULES",   value: "24+",  sub: "Enterprise services",   color: "#7b5ea7", fill: 72  },
  { label: "SECURITY LAYERS", value: "7",    sub: "Zero Trust · RBAC",     color: "#ff6b35", fill: 90  },
];

// ─── Components ───────────────────────────────────────────────

function AgentCard({ agent, index }: { agent: Agent; index: number }) {
  const Icon = agent.icon;
  const [hovered, setHovered] = useState(false);

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.05, duration: 0.3 }}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      className="relative rounded-[10px] p-4 text-center cursor-pointer transition-all duration-200"
      style={{
        background: hovered ? `${agent.color}08` : "rgb(10, 21, 32)",
        border: `1px solid ${hovered ? agent.color + "40" : "rgba(255,255,255,0.05)"}`,
        transform: hovered ? "scale(1.03) translateY(-2px)" : "scale(1)",
        boxShadow: hovered ? `0 0 20px ${agent.color}18` : "none",
      }}
    >
      <Icon size={22} style={{ color: agent.color, margin: "0 auto 6px" }} />
      <div className="text-[9px] font-bold tracking-[1px] text-white">{agent.name}</div>
      <div className="text-[9px] mt-1" style={{ color: "#4a6070", fontFamily: "var(--font-mono)" }}>
        {agent.description}
      </div>
      <div
        className="w-[6px] h-[6px] rounded-full mx-auto mt-2"
        style={{
          background: agent.status === "running" ? "#00ff88" : agent.status === "error" ? "#ff4444" : `${agent.color}80`,
          boxShadow: agent.status === "running" ? "0 0 6px #00ff88" : "none",
        }}
      />
    </motion.div>
  );
}

function MetricCard({ metric, index }: { metric: Metric; index: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.08, duration: 0.35 }}
      className="nexora-card p-4 relative overflow-hidden"
    >
      <div
        className="absolute top-0 left-0 right-0 h-[2px]"
        style={{ background: metric.color }}
      />
      <div className="text-[10px] tracking-[2px] mb-2" style={{ color: "#4a6070", fontFamily: "var(--font-mono)" }}>
        {metric.label}
      </div>
      <div className="text-[26px] font-black" style={{ color: metric.color, fontFamily: "var(--font-mono)" }}>
        {metric.value}
      </div>
      <div className="text-[10px] mt-1" style={{ color: "#4a6070" }}>{metric.sub}</div>
      <div className="h-[2px] mt-3 rounded-full" style={{ background: "rgba(255,255,255,0.05)" }}>
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${metric.fill}%` }}
          transition={{ delay: 0.5 + index * 0.1, duration: 0.8, ease: "easeOut" }}
          className="h-full rounded-full"
          style={{ background: metric.color }}
        />
      </div>
    </motion.div>
  );
}

// ─── Main Page ────────────────────────────────────────────────

export default function DashboardPage() {
  const [time, setTime] = useState("");
  const [activeSection, setActiveSection] = useState("dashboard");

  useEffect(() => {
    const update = () => {
      setTime(new Date().toLocaleTimeString("en-US", { hour12: false }));
    };
    update();
    const interval = setInterval(update, 1000);
    return () => clearInterval(interval);
  }, []);

  const navItems = [
    { id: "dashboard",   label: "Dashboard",    icon: LayoutDashboard },
    { id: "agents",      label: "Agents",       icon: Bot },
    { id: "workflows",   label: "Workflows",    icon: Zap },
    { id: "plugins",     label: "Plugins",      icon: Puzzle },
    { id: "cloud",       label: "Cloud",        icon: Cloud },
    { id: "monitoring",  label: "Monitoring",   icon: Activity },
    { id: "security",    label: "Security",     icon: Shield },
    { id: "settings",    label: "Settings",     icon: Settings },
  ];

  return (
    <div className="flex min-h-screen scanline">
      {/* ─── Sidebar ─── */}
      <aside className="sidebar">
        <div className="p-5 border-b" style={{ borderColor: "rgba(0,212,255,0.08)" }}>
          <div className="flex items-center gap-3">
            <div
              className="w-9 h-9 rounded-lg flex items-center justify-center text-sm font-black text-black"
              style={{ background: "linear-gradient(135deg, #00d4ff, #7b5ea7)", boxShadow: "0 0 16px rgba(0,212,255,0.4)" }}
            >
              NX
            </div>
            <div>
              <div className="font-black text-[15px] tracking-[3px] gradient-text">NEXORA</div>
              <div className="text-[9px] tracking-[1.5px]" style={{ color: "#4a6070", fontFamily: "var(--font-mono)" }}>
                v1.0.0-ALPHA
              </div>
            </div>
          </div>
        </div>

        <nav className="p-3 mt-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveSection(item.id)}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg mb-1 transition-all duration-150 text-left"
                style={{
                  background: isActive ? "rgba(0,212,255,0.08)" : "transparent",
                  border: `1px solid ${isActive ? "rgba(0,212,255,0.2)" : "transparent"}`,
                  color: isActive ? "#00d4ff" : "#4a6070",
                }}
              >
                <Icon size={15} />
                <span className="text-[12px] font-medium">{item.label}</span>
                {isActive && <ChevronRight size={12} className="ml-auto" />}
              </button>
            );
          })}
        </nav>

        <div className="absolute bottom-0 left-0 right-0 p-4 border-t" style={{ borderColor: "rgba(0,212,255,0.08)" }}>
          <div className="flex items-center gap-2 mb-2">
            <div className="status-dot healthy" />
            <span className="text-[10px]" style={{ color: "#00ff88", fontFamily: "var(--font-mono)" }}>SYSTEM ONLINE</span>
          </div>
          <div className="text-[9px]" style={{ color: "#4a6070", fontFamily: "var(--font-mono)" }}>
            {time}
          </div>
          <div className="text-[9px] mt-1" style={{ color: "#2a4050" }}>
            Trustora Digital
          </div>
        </div>
      </aside>

      {/* ─── Main Content ─── */}
      <main className="main-content flex-1 p-6">

        {/* Header */}
        <div className="flex items-center justify-between mb-6 pb-4 border-b" style={{ borderColor: "rgba(0,212,255,0.1)" }}>
          <div>
            <div className="text-[10px] tracking-[3px] mb-1" style={{ color: "#00d4ff", fontFamily: "var(--font-mono)" }}>
              ◈ AI OPERATING SYSTEM
            </div>
            <h1 className="text-[26px] font-black leading-tight">
              Autonomous <span className="gradient-text">AI Civilization</span>
            </h1>
            <p className="text-[12px] mt-1" style={{ color: "#4a6070", fontFamily: "var(--font-mono)" }}>
              Multi-agent infrastructure · Open-source community core · Created by Iwa Permana
            </p>
          </div>
          <div className="flex items-center gap-3">
            <div
              className="flex items-center gap-2 px-3 py-1.5 rounded-full text-[11px]"
              style={{ background: "rgba(0,255,136,0.08)", border: "1px solid rgba(0,255,136,0.25)", color: "#00ff88", fontFamily: "var(--font-mono)" }}
            >
              <div className="status-dot healthy" />
              SYSTEM ONLINE
            </div>
            <Bell size={16} style={{ color: "#4a6070", cursor: "pointer" }} />
          </div>
        </div>

        {/* Metrics */}
        <div className="nexora-grid-4 mb-6">
          {METRICS.map((metric, i) => (
            <MetricCard key={metric.label} metric={metric} index={i} />
          ))}
        </div>

        {/* Main Grid */}
        <div className="grid gap-4" style={{ gridTemplateColumns: "1fr 260px" }}>

          {/* Agent Network */}
          <div className="nexora-card overflow-hidden">
            <div
              className="flex items-center justify-between px-5 py-3.5 border-b"
              style={{ borderColor: "rgba(0,212,255,0.1)" }}
            >
              <span className="text-[11px] font-bold tracking-[2px]" style={{ color: "#00d4ff", fontFamily: "var(--font-mono)" }}>
                ◈ AGENT NETWORK
              </span>
              <span
                className="text-[10px] px-2 py-0.5 rounded"
                style={{ background: "rgba(0,212,255,0.1)", color: "#00d4ff", border: "1px solid rgba(0,212,255,0.2)", fontFamily: "var(--font-mono)" }}
              >
                12 AGENTS
              </span>
            </div>
            <div className="p-4 grid gap-2.5" style={{ gridTemplateColumns: "repeat(4, 1fr)" }}>
              {AGENTS.map((agent, i) => (
                <AgentCard key={agent.id} agent={agent} index={i} />
              ))}
            </div>
          </div>

          {/* Sidebar Panels */}
          <div className="flex flex-col gap-4">

            {/* Editions */}
            <div className="nexora-card overflow-hidden">
              <div
                className="px-4 py-3 border-b"
                style={{ borderColor: "rgba(0,212,255,0.1)" }}
              >
                <span className="text-[11px] font-bold tracking-[2px]" style={{ color: "#00d4ff", fontFamily: "var(--font-mono)" }}>
                  ◈ EDITIONS
                </span>
              </div>
              <div className="p-3 flex flex-col gap-2">
                {[
                  { icon: "🌐", name: "COMMUNITY", desc: "Free · self-hosted · MIT",    color: "#00d4ff", bg: "rgba(0,212,255,0.04)",    border: "rgba(0,212,255,0.2)" },
                  { icon: "☁️", name: "CLOUD",     desc: "SaaS · managed · GPU",         color: "#7b5ea7", bg: "rgba(123,94,167,0.06)",   border: "rgba(123,94,167,0.3)" },
                  { icon: "🏢", name: "ENTERPRISE", desc: "SSO · RBAC · SIEM · audit",  color: "#ffd700", bg: "rgba(255,215,0,0.04)",    border: "rgba(255,215,0,0.2)" },
                ].map((ed) => (
                  <div
                    key={ed.name}
                    className="flex items-center gap-3 p-3 rounded-lg cursor-pointer transition-opacity hover:opacity-80"
                    style={{ background: ed.bg, border: `1px solid ${ed.border}` }}
                  >
                    <span className="text-lg">{ed.icon}</span>
                    <div>
                      <div className="text-[11px] font-bold" style={{ color: ed.color }}>{ed.name}</div>
                      <div className="text-[10px] mt-0.5" style={{ color: "#4a6070", fontFamily: "var(--font-mono)" }}>{ed.desc}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Stack */}
            <div className="nexora-card overflow-hidden">
              <div className="px-4 py-3 border-b" style={{ borderColor: "rgba(0,212,255,0.1)" }}>
                <span className="text-[11px] font-bold tracking-[2px]" style={{ color: "#00d4ff", fontFamily: "var(--font-mono)" }}>
                  ◈ TECH STACK
                </span>
              </div>
              <div className="p-3 flex flex-col gap-0">
                {[
                  { name: "Frontend",  badge: "Next.js 15 · React",     color: "#00d4ff" },
                  { name: "Backend",   badge: "FastAPI · Python",        color: "#00ff88" },
                  { name: "Database",  badge: "PG · Redis · Qdrant",     color: "#7b5ea7" },
                  { name: "DevOps",    badge: "Docker · K8s",            color: "#ff6b35" },
                  { name: "Security",  badge: "Wazuh · Vault · Falco",   color: "#ffd700" },
                ].map((item) => (
                  <div
                    key={item.name}
                    className="flex items-center justify-between py-2 border-b"
                    style={{ borderColor: "rgba(255,255,255,0.03)" }}
                  >
                    <span className="text-[11px]" style={{ fontFamily: "var(--font-mono)", color: "#e0e8f0" }}>{item.name}</span>
                    <span
                      className="text-[9px] px-2 py-0.5 rounded-full"
                      style={{ background: `${item.color}18`, color: item.color, border: `1px solid ${item.color}30`, fontFamily: "var(--font-mono)" }}
                    >
                      {item.badge}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div
          className="mt-6 pt-4 flex items-center justify-between border-t"
          style={{ borderColor: "rgba(0,212,255,0.08)" }}
        >
          <div className="text-[10px]" style={{ color: "#4a6070", fontFamily: "var(--font-mono)" }}>
            Created by <span style={{ color: "#00d4ff" }}>Iwa Permana</span> · Developed by{" "}
            <span style={{ color: "#00d4ff" }}>Trustora Digital</span>
          </div>
          <div className="text-[10px]" style={{ color: "#4a6070", fontFamily: "var(--font-mono)" }}>
            NEXORA v1.0.0 · MIT License (Community Core)
          </div>
        </div>
      </main>
    </div>
  );
}
