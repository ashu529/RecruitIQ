import { useRef, useState } from 'react'
import { AlertTriangle, FileText, Loader2, Trash2, UploadCloud } from 'lucide-react'

const MAX_FILES_PER_BATCH = 5
const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function getFileKey(file) {
  return `${file.name}::${file.size}::${file.lastModified}`
}

export default function ResumeUploadZone({
  onUpload,
  isUploading = false,
  disabled = false,
}) {
  const fileInputRef = useRef(null)
  const submitLockRef = useRef(false)
  const [selectedFiles, setSelectedFiles] = useState([])
  const [validationMessages, setValidationMessages] = useState([])
  const [isDragging, setIsDragging] = useState(false)

  function addCandidateFiles(fileList) {
    const incoming = Array.from(fileList || [])
    if (incoming.length === 0) return

    const nextMessages = []
    const existingKeys = new Set(selectedFiles.map(getFileKey))
    const accepted = [...selectedFiles]

    for (const file of incoming) {
      const lowerName = (file.name || '').toLowerCase()
      if (!lowerName.endsWith('.pdf')) {
        nextMessages.push(`"${file.name}" skipped: only .pdf files are allowed.`)
        continue
      }

      if (file.size === 0) {
        nextMessages.push(`"${file.name}" skipped: file is empty.`)
        continue
      }

      if (file.size > MAX_FILE_SIZE_BYTES) {
        nextMessages.push(`"${file.name}" skipped: exceeds the 5 MB limit.`)
        continue
      }

      const key = getFileKey(file)
      if (existingKeys.has(key)) {
        nextMessages.push(`"${file.name}" is already selected.`)
        continue
      }

      if (accepted.length >= MAX_FILES_PER_BATCH) {
        nextMessages.push(
          `Maximum ${MAX_FILES_PER_BATCH} resumes per batch reached; "${file.name}" was not added.`
        )
        continue
      }

      existingKeys.add(key)
      accepted.push(file)
    }

    setSelectedFiles(accepted)
    setValidationMessages(nextMessages)
  }

  function handleDrop(event) {
    event.preventDefault()
    setIsDragging(false)
    if (disabled || isUploading) return
    addCandidateFiles(event.dataTransfer?.files)
  }

  function handleRemoveFile(keyToRemove) {
    setSelectedFiles((prev) => prev.filter((f) => getFileKey(f) !== keyToRemove))
    setValidationMessages([])
  }

  async function handleUploadClick() {
    if (
      disabled ||
      isUploading ||
      submitLockRef.current ||
      selectedFiles.length === 0
    ) {
      return
    }

    submitLockRef.current = true
    setValidationMessages([])
    try {
      const succeeded = await onUpload?.(selectedFiles)
      if (succeeded) {
        setSelectedFiles([])
      }
    } finally {
      submitLockRef.current = false
    }
  }

  const isBusy = disabled || isUploading

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Upload Candidate Resumes
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Upload up to {MAX_FILES_PER_BATCH} PDF resumes (max 5 MB each) to evaluate against this role.
          </p>
        </div>
        {selectedFiles.length > 0 && !isBusy && (
          <button
            type="button"
            onClick={() => {
              setSelectedFiles([])
              setValidationMessages([])
            }}
            className="text-xs font-medium text-slate-600 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            Clear all
          </button>
        )}
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault()
          if (!isBusy) setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-8 text-center transition ${
          isDragging
            ? 'border-indigo-500 bg-indigo-50/60'
            : 'border-slate-300 bg-slate-50/60 hover:border-slate-400'
        } ${isBusy ? 'pointer-events-none opacity-60' : ''}`}
      >
        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
          <UploadCloud className="h-5 w-5" aria-hidden="true" />
        </div>
        <p className="mt-3 text-sm font-medium text-slate-800">
          Drag and drop PDF resumes here
        </p>
        <p className="mt-1 text-xs text-slate-500">
          PDF only • Up to {MAX_FILES_PER_BATCH} files • 5 MB max per file
        </p>
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          multiple
          disabled={isBusy}
          onChange={(e) => {
            addCandidateFiles(e.target.files)
            e.target.value = ''
          }}
          className="sr-only"
          aria-label="Select PDF resumes"
        />
        <button
          type="button"
          disabled={isBusy}
          onClick={() => fileInputRef.current?.click()}
          className="mt-4 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
        >
          Browse PDF Files
        </button>
      </div>

      {validationMessages.length > 0 && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
            <ul className="space-y-1">
              {validationMessages.map((msg, idx) => (
                <li key={`${msg}-${idx}`}>{msg}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {selectedFiles.length > 0 && (
        <ul className="mt-4 divide-y divide-slate-100 rounded-lg border border-slate-200">
          {selectedFiles.map((file) => {
            const key = getFileKey(file)
            return (
              <li
                key={key}
                className="flex items-center justify-between gap-3 px-3 py-2.5 text-sm"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  <FileText className="h-4 w-4 shrink-0 text-indigo-600" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-800">{file.name}</p>
                    <p className="text-xs text-slate-500">{formatFileSize(file.size)}</p>
                  </div>
                </div>
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={() => handleRemoveFile(key)}
                  aria-label={`Remove ${file.name}`}
                  className="rounded-md p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-rose-600 disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                </button>
              </li>
            )
          })}
        </ul>
      )}

      {isUploading && (
        <div
          aria-live="polite"
          className="mt-4 flex items-center gap-3 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-3 text-xs text-indigo-900"
        >
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-indigo-600" aria-hidden="true" />
          <div>
            <p className="font-semibold">Evaluating resumes with RecruitIQ agents...</p>
            <p className="mt-0.5 text-indigo-700">
              Parsing PDFs, matching skills, computing deterministic scores, and generating interview guides.
            </p>
          </div>
        </div>
      )}

      <button
        type="button"
        disabled={isBusy || selectedFiles.length === 0}
        onClick={handleUploadClick}
        className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
      >
        {isUploading ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            Processing {selectedFiles.length} {selectedFiles.length === 1 ? 'Resume' : 'Resumes'}...
          </>
        ) : (
          <>
            Evaluate {selectedFiles.length > 0 ? `${selectedFiles.length} ` : ''}
            {selectedFiles.length === 1 ? 'Resume' : 'Resumes'}
          </>
        )}
      </button>
    </div>
  )
}
