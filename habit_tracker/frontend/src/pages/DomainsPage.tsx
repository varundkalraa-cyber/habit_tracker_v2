import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, BarChart3, ChevronDown, ChevronRight, Pencil, Plus, RotateCcw } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../api/client";
import {
  archiveDomain,
  createDomain,
  fetchDomains,
  reactivateDomain,
  updateDomain,
} from "../api/domains";
import { formatApiErrorBanner } from "../api/errors";
import { queryKeys } from "../api/queryKeys";
import type { DomainCreate, DomainResponse, DomainUpdate } from "../api/types";
import { DomainFormModal } from "../components/domains/DomainFormModal";
import { DomainTasksPanel } from "../components/domains/DomainTasksPanel";
import { Badge, Banner, Button, Card } from "../components/ui";

interface DomainCardProps {
  domain: DomainResponse;
  isBusy: boolean;
  onEdit: (domain: DomainResponse) => void;
  onArchive: (domain: DomainResponse) => void;
  onReactivate: (domain: DomainResponse) => void;
}

function DomainCard({ domain, isBusy, onEdit, onArchive, onReactivate }: DomainCardProps) {
  const isArchived = !domain.is_active;
  const [isExpanded, setIsExpanded] = useState(false);

  return (
    <article
      className={`rounded-xl border border-slate-200 bg-white p-4 shadow-xs dark:border-slate-800 dark:bg-slate-900 ${
        isArchived ? "opacity-85" : ""
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              {domain.domain_name}
            </h2>
            <Badge variant={domain.is_primary ? "primary" : "neutral"}>
              {domain.is_primary ? "Primary" : "Secondary"}
            </Badge>
            <Badge variant="neutral">Minimum: {domain.minimum}</Badge>
            {isArchived ? (
              <>
                <Badge variant="archived">Archived</Badge>
                <Badge variant="inactive">Read-only</Badge>
              </>
            ) : null}
          </div>
          {domain.description ? (
            <p className="text-sm text-slate-600 dark:text-slate-400">{domain.description}</p>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            aria-expanded={isExpanded}
            onClick={() => setIsExpanded((prev) => !prev)}
          >
            {isExpanded ? (
              <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            Tasks
          </Button>
          <Button
            variant="secondary"
            size="sm"
            disabled={isArchived || isBusy}
            onClick={() => onEdit(domain)}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            Edit
          </Button>
          {isArchived ? (
            <Button
              variant="secondary"
              size="sm"
              disabled={isBusy}
              onClick={() => onReactivate(domain)}
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reactivate
            </Button>
          ) : (
            <Button
              variant="danger"
              size="sm"
              disabled={isBusy}
              onClick={() => onArchive(domain)}
            >
              <Archive className="h-3.5 w-3.5" aria-hidden="true" />
              Archive
            </Button>
          )}
          <Link
            to={`/domains/${domain.domain_id}`}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 transition-colors hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
            Analytics &amp; History
          </Link>
        </div>
      </div>

      {isExpanded ? <DomainTasksPanel domain={domain} /> : null}
    </article>
  );
}

export function DomainsPage() {
  const queryClient = useQueryClient();
  const [includeArchived, setIncludeArchived] = useState(false);
  const [pageError, setPageError] = useState<unknown>(null);
  const [modalState, setModalState] = useState<
    { open: false } | { open: true; mode: "create" } | { open: true; mode: "edit"; domain: DomainResponse }
  >({ open: false });

  const domainsQuery = useQuery({
    queryKey: queryKeys.domains(includeArchived),
    queryFn: () => fetchDomains(includeArchived),
  });

  const invalidateDomainDependents = async (domainId?: number) => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["domains"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      queryClient.invalidateQueries({ queryKey: ["day"] }),
      ...(domainId !== undefined
        ? [queryClient.invalidateQueries({ queryKey: queryKeys.domain(domainId) })]
        : []),
    ]);
  };

  const createMutation = useMutation({
    mutationFn: (payload: DomainCreate) => createDomain(payload),
    onSuccess: async (created) => {
      setPageError(null);
      await invalidateDomainDependents(created.domain_id);
      setModalState({ open: false });
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ domainId, payload }: { domainId: number; payload: DomainUpdate }) =>
      updateDomain(domainId, payload),
    onSuccess: async (updated) => {
      setPageError(null);
      await invalidateDomainDependents(updated.domain_id);
      setModalState({ open: false });
    },
  });

  const archiveMutation = useMutation({
    mutationFn: (domainId: number) => archiveDomain(domainId),
    onSuccess: async (archived) => {
      setPageError(null);
      await invalidateDomainDependents(archived.domain_id);
    },
    onError: (error) => {
      setPageError(error);
    },
  });

  const reactivateMutation = useMutation({
    mutationFn: (domainId: number) => reactivateDomain(domainId),
    onSuccess: async (reactivated) => {
      setPageError(null);
      await invalidateDomainDependents(reactivated.domain_id);
    },
    onError: (error) => {
      setPageError(error);
    },
  });

  const openCreateModal = () => {
    setPageError(null);
    createMutation.reset();
    updateMutation.reset();
    setModalState({ open: true, mode: "create" });
  };

  const openEditModal = (domain: DomainResponse) => {
    setPageError(null);
    createMutation.reset();
    updateMutation.reset();
    setModalState({ open: true, mode: "edit", domain });
  };

  const closeModal = () => {
    setModalState({ open: false });
  };

  const handleArchive = (domain: DomainResponse) => {
    setPageError(null);
    archiveMutation.mutate(domain.domain_id);
  };

  const handleReactivate = (domain: DomainResponse) => {
    setPageError(null);
    reactivateMutation.mutate(domain.domain_id);
  };

  const domains = domainsQuery.data ?? [];
  const activePrimaryCount = domains.filter((d) => d.is_active && d.is_primary).length;
  const domainSections = [
    { label: "Primary Domains", items: domains.filter((d) => d.is_active && d.is_primary) },
    { label: "Secondary Domains", items: domains.filter((d) => d.is_active && !d.is_primary) },
    { label: "Archived Domains", items: domains.filter((d) => !d.is_active) },
  ].filter((section) => section.items.length > 0);
  const actionErrorBanner = formatApiErrorBanner(
    pageError,
    "Unable to complete request. Please try again.",
    "Action failed"
  );
  const isActionBusy = archiveMutation.isPending || reactivateMutation.isPending;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Manage Domains
            </h1>
            <Badge variant={activePrimaryCount >= 3 ? "warning" : "primary"}>
              {activePrimaryCount} / 3 Primary
            </Badge>
          </div>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Configure your Primary and Secondary Domains, daily minimums, and Tasks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200">
            <input
              type="checkbox"
              checked={includeArchived}
              onChange={(event) => setIncludeArchived(event.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
            />
            Include archived
          </label>
          <Button onClick={openCreateModal}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            New Domain
          </Button>
        </div>
      </div>

      {actionErrorBanner ? (
        <Banner tone="error" title={actionErrorBanner.title}>
          {actionErrorBanner.message}
        </Banner>
      ) : null}

      {domainsQuery.isError ? (
        <Banner tone="error" title="Failed to load Domains">
          {domainsQuery.error instanceof ApiError
            ? domainsQuery.error.message
            : "Unable to load your Domains."}
        </Banner>
      ) : null}

      {domainsQuery.isPending ? (
        <Card className="p-6 text-sm text-slate-500 dark:text-slate-400">Loading Domains...</Card>
      ) : domains.length === 0 ? (
        <Card className="p-6 text-sm text-slate-500 dark:text-slate-400">
          No Domains found yet. Create your first Domain to start tracking daily Tasks.
        </Card>
      ) : (
        <div className="space-y-6">
          {domainSections.map((section) => (
            <section key={section.label} className="space-y-3" aria-label={section.label}>
              <h2 className="text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400">
                {section.label}
              </h2>
              <div className="space-y-3">
                {section.items.map((domain) => (
                  <DomainCard
                    key={domain.domain_id}
                    domain={domain}
                    isBusy={isActionBusy}
                    onEdit={openEditModal}
                    onArchive={handleArchive}
                    onReactivate={handleReactivate}
                  />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}

      <DomainFormModal
        open={modalState.open}
        mode={modalState.open ? modalState.mode : "create"}
        initialDomain={modalState.open && modalState.mode === "edit" ? modalState.domain : null}
        activePrimaryCount={activePrimaryCount}
        isEditingPrimary={
          modalState.open && modalState.mode === "edit" ? modalState.domain.is_primary : false
        }
        isSubmitting={createMutation.isPending || updateMutation.isPending}
        error={
          modalState.open && modalState.mode === "edit"
            ? updateMutation.error
            : createMutation.error
        }
        onClose={closeModal}
        onSubmitCreate={async (payload) => {
          try {
            await createMutation.mutateAsync(payload);
          } catch {
            // Error is surfaced by createMutation.error
          }
        }}
        onSubmitEdit={async (domainId, payload) => {
          try {
            await updateMutation.mutateAsync({ domainId, payload });
          } catch {
            // Error is surfaced by updateMutation.error
          }
        }}
      />
    </div>
  );
}
