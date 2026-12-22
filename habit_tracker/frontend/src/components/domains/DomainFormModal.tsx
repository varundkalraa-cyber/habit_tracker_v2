import { useEffect, useState, type FormEvent } from "react";
import { formatApiErrorBanner } from "../../api/errors";
import type { DomainCreate, DomainResponse, DomainUpdate } from "../../api/types";
import { Banner, Button, Modal } from "../ui";

export interface DomainFormModalProps {
  open: boolean;
  mode: "create" | "edit";
  initialDomain?: DomainResponse | null;
  activePrimaryCount?: number;
  isEditingPrimary?: boolean;
  isSubmitting: boolean;
  error: unknown;
  onClose: () => void;
  onSubmitCreate: (payload: DomainCreate) => Promise<void> | void;
  onSubmitEdit: (domainId: number, payload: DomainUpdate) => Promise<void> | void;
}

export function DomainFormModal({
  open,
  mode,
  initialDomain,
  activePrimaryCount = 0,
  isEditingPrimary,
  isSubmitting,
  error,
  onClose,
  onSubmitCreate,
  onSubmitEdit,
}: DomainFormModalProps) {
  const [domainName, setDomainName] = useState("");
  const [description, setDescription] = useState("");
  const [minimum, setMinimum] = useState("1");
  const [isPrimary, setIsPrimary] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setLocalError(null);
    if (mode === "edit" && initialDomain) {
      setDomainName(initialDomain.domain_name);
      setDescription(initialDomain.description ?? "");
      setMinimum(String(initialDomain.minimum));
      setIsPrimary(initialDomain.is_primary);
    } else {
      setDomainName("");
      setDescription("");
      setMinimum("1");
      setIsPrimary(false);
    }
  }, [open, mode, initialDomain]);

  const isAlreadyPrimary = isEditingPrimary ?? (mode === "edit" && Boolean(initialDomain?.is_primary));
  const isPrimaryLimitReached = activePrimaryCount >= 3 && !isAlreadyPrimary;

  const serverError = formatApiErrorBanner(error, "Unable to save Domain. Please try again.");

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLocalError(null);

    const trimmedName = domainName.trim();
    if (!trimmedName) {
      setLocalError("Domain name is required.");
      return;
    }

    const minAllowed = isPrimary ? 1 : 0;
    const parsedMinimum = Number(minimum);
    if (!Number.isInteger(parsedMinimum) || parsedMinimum < minAllowed) {
      setLocalError(
        isPrimary
          ? "Daily minimum must be a whole number of at least 1 for Primary Domains."
          : "Daily minimum must be a whole number of at least 0 for Secondary Domains."
      );
      return;
    }

    const trimmedDescription = description.trim();
    const normalizedDescription = trimmedDescription.length > 0 ? trimmedDescription : null;

    if (mode === "edit" && initialDomain) {
      await onSubmitEdit(initialDomain.domain_id, {
        domain_name: trimmedName,
        description: normalizedDescription,
        is_primary: isPrimary,
        minimum: parsedMinimum,
      });
    } else {
      await onSubmitCreate({
        domain_name: trimmedName,
        description: normalizedDescription,
        is_primary: isPrimary,
        minimum: parsedMinimum,
      });
    }
  };

  return (
    <Modal
      open={open}
      title={mode === "edit" ? "Edit Domain" : "New Domain"}
      onClose={onClose}
    >
      {localError ? (
        <Banner tone="error" title="Validation error" className="mb-4">
          {localError}
        </Banner>
      ) : serverError ? (
        <Banner tone="error" title={serverError.title} className="mb-4">
          {serverError.message}
        </Banner>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div>
          <label
            htmlFor="domain-name"
            className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200"
          >
            Domain Name
          </label>
          <input
            id="domain-name"
            name="domain_name"
            type="text"
            value={domainName}
            onChange={(event) => setDomainName(event.target.value)}
            placeholder="e.g. Coding, Fitness"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        <div>
          <label
            htmlFor="domain-description"
            className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200"
          >
            Description <span className="font-normal text-slate-400">(optional)</span>
          </label>
          <input
            id="domain-description"
            name="description"
            type="text"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="What does winning this Domain look like?"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        <div>
          <label
            htmlFor="domain-minimum"
            className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200"
          >
            Daily Minimum
          </label>
          <input
            id="domain-minimum"
            name="minimum"
            type="number"
            min={isPrimary ? 1 : 0}
            step={1}
            value={minimum}
            onChange={(event) => setMinimum(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {isPrimary
              ? "Primary Domains require at least 1 daily task."
              : "Secondary Domains can be set to 0 if you don't need a daily task."}
          </p>
        </div>

        <div className="space-y-1.5">
          <label
            className={`flex items-center gap-2 text-sm font-medium ${
              isPrimaryLimitReached
                ? "cursor-not-allowed text-slate-400 dark:text-slate-500"
                : "cursor-pointer text-slate-700 dark:text-slate-200"
            }`}
          >
            <input
              type="checkbox"
              checked={isPrimary}
              disabled={isPrimaryLimitReached}
              onChange={(event) => {
                const nextPrimary = event.target.checked;
                setIsPrimary(nextPrimary);
                if (nextPrimary && Number(minimum) < 1) {
                  setMinimum("1");
                }
              }}
              className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
            />
            Primary Domain
          </label>
          {isPrimaryLimitReached ? (
            <p className="text-xs text-amber-700 dark:text-amber-300">
              Maximum of 3 active Primary Domains reached — archive or demote one first.
            </p>
          ) : null}
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting
              ? "Saving..."
              : mode === "edit"
                ? "Save Changes"
                : "Create Domain"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
