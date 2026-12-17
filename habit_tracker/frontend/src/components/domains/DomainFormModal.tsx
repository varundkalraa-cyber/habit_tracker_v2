import { useEffect, useState, type FormEvent } from "react";
import { ApiError } from "../../api/client";
import type { DomainCreate, DomainResponse, DomainUpdate } from "../../api/types";
import { Banner, Button, Modal } from "../ui";

export interface DomainFormModalProps {
  open: boolean;
  mode: "create" | "edit";
  initialDomain?: DomainResponse | null;
  isSubmitting: boolean;
  error: unknown;
  onClose: () => void;
  onSubmitCreate: (payload: DomainCreate) => Promise<void> | void;
  onSubmitEdit: (domainId: number, payload: DomainUpdate) => Promise<void> | void;
}

function getDomainErrorBanner(error: unknown): { title: string; message: string } | null {
  if (!error) return null;
  if (error instanceof ApiError) {
    if (error.code === "DOMAIN_NAME_ALREADY_EXISTS") {
      return {
        title: "Duplicate Domain name",
        message: error.message,
      };
    }
    if (error.code === "DOMAIN_ARCHIVED") {
      return {
        title: "Domain is archived",
        message: error.message,
      };
    }
    if (error.status === 422) {
      return {
        title: "Validation error",
        message: error.message,
      };
    }
    return {
      title: "Request failed",
      message: error.message,
    };
  }
  return {
    title: "Request failed",
    message: "Unable to save Domain. Please try again.",
  };
}

export function DomainFormModal({
  open,
  mode,
  initialDomain,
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

  const serverError = getDomainErrorBanner(error);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLocalError(null);

    const trimmedName = domainName.trim();
    if (!trimmedName) {
      setLocalError("Domain name is required.");
      return;
    }

    const parsedMinimum = Number(minimum);
    if (!Number.isInteger(parsedMinimum) || parsedMinimum < 1) {
      setLocalError("Daily minimum must be a whole number of at least 1.");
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
            min={1}
            step={1}
            value={minimum}
            onChange={(event) => setMinimum(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        <label className="flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-200">
          <input
            type="checkbox"
            checked={isPrimary}
            onChange={(event) => setIsPrimary(event.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
          />
          Primary Domain
        </label>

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
