import { ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { LegalPageLayout } from "../components/LegalPageLayout";
import { GlassCard } from "../components/ui";

export function PrivacyPolicyPage() {
  return (
    <LegalPageLayout>
      <GlassCard className="p-6 sm:p-8 space-y-6">
        <div className="space-y-2.5 border-b border-border-token pb-5">
          <div className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-xs font-semibold text-accent-text">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Draft Policy — Owner Review Required</span>
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-text-primary">
            Privacy Policy
          </h1>
          <p className="text-sm text-text-muted leading-relaxed">
            This draft summarizes how AI Study Pal V2 handles your account, uploaded study materials, and optional AI processing.
          </p>
        </div>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            1. Information We Collect
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            We store your account name, email address, verification status, optional profile avatar, optional linked Google account email and identifier, study preferences, and the academic records you create (subjects, uploaded PDFs, extracted page text, syllabus and past-paper analyses, quizzes, mock exams, mistake records, revision flashcards, study plans, and AI Viva or Mentor conversations).
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            2. Uploaded Documents &amp; Private Storage
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            Uploaded study PDFs and profile avatars are stored outside publicly served web directories and are accessible only to your authenticated account. Your uploaded content is isolated from other users.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            3. AI Processing &amp; Third-Party Providers
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            Core study features—including syllabus gap analysis, past-paper grouping, quizzes, mock exams, spaced-repetition flashcards, and offline study help—run locally without sending content to external AI providers. Sending selected study excerpts to Google Gemini is strictly opt-in through Data &amp; Privacy and is subject to daily usage limits. When enabled, external AI requests are governed by the external provider&apos;s own terms and retention practices.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            4. Authentication &amp; Cookies
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            We use essential HttpOnly session cookies, CSRF security tokens, and optional signed remember-me cookies backed by server-side session records. Coarse browser, operating system, and device category labels are stored so you can review and sign out active sessions; raw IP addresses and browser fingerprints are not saved in session records.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            5. Data Export, Retention &amp; Deletion
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            You can download your data as a ZIP archive or delete your account from Profile &amp; Settings after verifying your identity. Account deletion removes your live database records, uploaded PDFs, and avatar from active storage, and signs out all active sessions. If a file is temporarily locked during deletion, cleanup is queued for automatic retry. Historical offline database backups, when maintained by the operator, are not retroactively edited and expire according to the operator&apos;s backup schedule.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            6. Contact Information
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            Privacy inquiries: <span className="font-medium text-text-primary">[Operator Contact Email — Pending Owner Review]</span>. See also our{" "}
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
