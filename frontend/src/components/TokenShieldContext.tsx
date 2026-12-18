"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { fetchHealth, fetchProjects } from "@/lib/api";
import { FALLBACK_PROJECTS } from "@/lib/mockData";
import type { ApiKeyIssued, HealthResponse, ProjectResponse, TimeRange } from "@/lib/types";

interface TokenShieldContextValue {
  projects: ProjectResponse[];
  selectedProject: ProjectResponse;
  selectedProjectId: string;
  setSelectedProjectId: (id: string) => void;
  projectsLive: boolean;
  timeRange: TimeRange;
  setTimeRange: (range: TimeRange) => void;
  health: HealthResponse | null;
  healthLive: boolean;
  refreshMetadata: () => Promise<void>;
  isCreateKeyModalOpen: boolean;
  openCreateKeyModal: () => void;
  closeCreateKeyModal: () => void;
  lastIssuedKey: ApiKeyIssued | null;
  setLastIssuedKey: (key: ApiKeyIssued | null) => void;
}

const TokenShieldContext = createContext<TokenShieldContextValue | null>(null);

export function TokenShieldProvider({ children }: { children: React.ReactNode }) {
  const [projects, setProjects] = useState<ProjectResponse[]>(FALLBACK_PROJECTS);
  const [selectedProjectId, setSelectedProjectId] = useState<string>(FALLBACK_PROJECTS[0].id);
  const [projectsLive, setProjectsLive] = useState<boolean>(false);
  const [timeRange, setTimeRange] = useState<TimeRange>("24h");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLive, setHealthLive] = useState<boolean>(false);
  const [isCreateKeyModalOpen, setIsCreateKeyModalOpen] = useState<boolean>(false);
  const [lastIssuedKey, setLastIssuedKey] = useState<ApiKeyIssued | null>(null);

  const refreshMetadata = useCallback(async () => {
    const [healthRes, projRes] = await Promise.all([fetchHealth(), fetchProjects()]);

    setHealth(healthRes.data);
    setHealthLive(healthRes.live);

    if (projRes.live && projRes.data.length > 0) {
      setProjects(projRes.data);
      setProjectsLive(true);
      setSelectedProjectId((prev) =>
        projRes.data.some((p) => p.id === prev) ? prev : projRes.data[0].id
      );
    } else {
      setProjects(FALLBACK_PROJECTS);
      setProjectsLive(false);
    }
  }, []);

  useEffect(() => {
    void refreshMetadata();
  }, [refreshMetadata]);

  const selectedProject = useMemo(
    () => projects.find((p) => p.id === selectedProjectId) ?? projects[0] ?? FALLBACK_PROJECTS[0],
    [projects, selectedProjectId]
  );

  const openCreateKeyModal = useCallback(() => setIsCreateKeyModalOpen(true), []);
  const closeCreateKeyModal = useCallback(() => setIsCreateKeyModalOpen(false), []);

  const value = useMemo<TokenShieldContextValue>(
    () => ({
      projects,
      selectedProject,
      selectedProjectId: selectedProject.id,
      setSelectedProjectId,
      projectsLive,
      timeRange,
      setTimeRange,
      health,
      healthLive,
      refreshMetadata,
      isCreateKeyModalOpen,
      openCreateKeyModal,
      closeCreateKeyModal,
      lastIssuedKey,
      setLastIssuedKey,
    }),
    [
      projects,
      selectedProject,
      projectsLive,
      timeRange,
      health,
      healthLive,
      refreshMetadata,
      isCreateKeyModalOpen,
      openCreateKeyModal,
      closeCreateKeyModal,
      lastIssuedKey,
    ]
  );

  return <TokenShieldContext.Provider value={value}>{children}</TokenShieldContext.Provider>;
}

export function useTokenShield(): TokenShieldContextValue {
  const ctx = useContext(TokenShieldContext);
  if (!ctx) {
    throw new Error("useTokenShield must be used inside TokenShieldProvider");
  }
  return ctx;
}
