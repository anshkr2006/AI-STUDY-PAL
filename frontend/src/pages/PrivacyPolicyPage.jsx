import { ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { LegalPageLayout } from "../components/LegalPageLayout";
import { GlassCard } from "../components/ui";

const LAST_UPDATED = "December 31, 2026";
const SUPPORT_EMAIL = "aistudypal.support@gmail.com";
const WEBSITE_URL = "https://ai-study-pal-production.up.railway.app";

export function PrivacyPolicyPage() {
  return (
    <LegalPageLayout>
      <GlassCard className="p-6 sm:p-8 space-y-6">
        <div className="space-y-2.5 border-b border-border-token pb-5">
          <div className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-xs font-semibold text-accent-text">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Last Updated: {LAST_UPDATED}</span>
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-text-primary">
            Privacy Policy
          </h1>
          <p className="text-sm text-text-muted leading-relaxed">
            This Privacy Policy explains how <strong className="text-text-primary">AI Study Pal</strong> (operated by{" "}
            <strong className="text-text-primary">Ansh Kumar</strong> at{" "}
            <a
              href={WEBSITE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-accent-text hover:underline break-all"
            >
              {WEBSITE_URL}
            </a>
            ) collects, processes, stores, and deletes your information during the public beta.
          </p>
        </div>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            1. Account Information &amp; Academic Data
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            When you create an account, we store your name, email address, email verification status, optional profile avatar, and study preferences. As you use the platform, we store the academic records you create, including subjects, uploaded PDFs, extracted page text, syllabus and past-paper (PYQ) analyses, quizzes, mock exams, mistake records, adaptive practice sessions, revision flashcards, study plans, and Viva or AI Mentor conversations.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            2. Google Authentication &amp; Email Verification
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            If you choose <strong className="text-text-primary">Continue with Google</strong>, authentication runs via Google Identity Services. We verify the Google ID token and store your Google account identifier and email address solely to sign you in or link your account; we do not request access to your Gmail, Google Drive, or Calendar. Transactional emails for signup OTP verification and password recovery are sent over HTTPS using <strong className="text-text-primary">Brevo</strong>, subject to daily sending limits. Verification OTPs and reset tokens are stored as cryptographic HMAC hashes and expire automatically.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            3. Hosting, Database &amp; Private Object Storage
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            The web application is hosted on <strong className="text-text-primary">Railway</strong>, and structured account and academic records are stored in a <strong className="text-text-primary">Neon PostgreSQL</strong> database. Uploaded study PDFs and profile avatars are stored in private, S3-compatible <strong className="text-text-primary">Railway object storage</strong> (outside publicly served web directories) under user-scoped keys and enforced per-user storage limits (50 MB for registered accounts; 15 MB for Guest Demo). Access is restricted to your authenticated session.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            4. Local ONNX Processing &amp; Optional Google Gemini Sharing
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            Core study features—including PDF text extraction, syllabus gap analysis, PYQ clustering, question generation, mock exams, spaced-repetition flashcards, and offline study responses—run locally on the server using deterministic NLP and a bundled quantized <strong className="text-text-primary">INT8 ONNX MiniLM</strong> embedding model without sending your data to external AI services. Sending selected study excerpts and prompts to <strong className="text-text-primary">Google Gemini</strong> is strictly opt-in through Profile &amp; Settings → Data &amp; Privacy (disabled by default) and is subject to daily per-user and global quotas. When enabled, external requests are governed by Google&apos;s own terms and data-handling practices.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            5. Guest Demo Data, Expiration &amp; Cleanup
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            Guest Demo provides a temporary, isolated workspace seeded with sample materials for a limited 60-minute session with stricter upload (up to 3 personal PDFs, max 5 MB each within a 15 MB budget) and AI quotas. Do not upload sensitive personal documents in Guest Demo. When you click <strong className="text-text-primary">Exit Demo</strong> or your guest session expires, your temporary guest database records, uploaded PDFs, and session files are removed automatically by immediate or periodic cleanup.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            6. Cookies &amp; Session Management
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            AI Study Pal uses essential <code className="rounded bg-surface-muted px-1 py-0.5 text-xs">HttpOnly</code> session cookies, CSRF protection tokens, and optional signed remember-me cookies backed by server-side session records. Coarse browser, operating system, and device category labels are stored so you can view and revoke active sessions in Settings; raw IP addresses and browser fingerprints are not saved in session records.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            7. Feedback Collection (Google Forms)
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            Optional feedback links open an external <strong className="text-text-primary">Google Form</strong> in a new tab. AI Study Pal does not append your user ID, email address, or tracking parameters to the form URL. Any feedback you choose to submit is governed by Google&apos;s privacy policy.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            8. Data Export, Retention, Deletion &amp; Backup Limitations
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            You can export your account data as a ZIP archive or permanently delete your account at any time from Profile &amp; Settings after verifying your identity. Account deletion removes your live database records, uploaded PDFs, and profile avatar from active storage and revokes all active sessions; if a storage object cannot be deleted immediately due to a transient error, it is queued for automatic retry. Because this service is operated as a temporary public beta, no fixed long-term retention period is guaranteed, and historical database backups or snapshots maintained by infrastructure providers (such as Neon) are not retroactively edited after deletion.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            9. Contact Information
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            For privacy or data requests, contact <strong className="text-text-primary">Ansh Kumar</strong> at{" "}
            <a
              href={`mailto:${SUPPORT_EMAIL}`}
              className="font-semibold text-accent-text hover:underline"
            >
              {SUPPORT_EMAIL}
            </a>
            . Please also review our{" "}
            <Link to="/terms" className="font-semibold text-accent-text hover:underline">
              Terms of Use
            </Link>
            .
          </p>
        </section>
      </GlassCard>
    </LegalPageLayout>
  );
}
