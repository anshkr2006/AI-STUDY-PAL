import { FileText } from "lucide-react";
import { Link } from "react-router-dom";
import { LegalPageLayout } from "../components/LegalPageLayout";
import { GlassCard } from "../components/ui";

export function TermsOfUsePage() {
  return (
    <LegalPageLayout>
      <GlassCard className="p-6 sm:p-8 space-y-6">
        <div className="space-y-2.5 border-b border-border-token pb-5">
          <div className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-xs font-semibold text-accent-text">
            <FileText className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Draft Terms — Owner Review Required</span>
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-text-primary">
            Terms of Use
          </h1>
          <p className="text-sm text-text-muted leading-relaxed">
            This draft outlines acceptable use and academic limitations for AI Study Pal V2.
          </p>
        </div>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            1. Account &amp; User Responsibilities
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            You are responsible for keeping your account credentials secure and uploading only study materials you are permitted to use. You must not attempt to bypass authentication, rate limits, or storage isolation controls.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            2. Academic Limitations &amp; AI Accuracy
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            AI Study Pal V2 is an exam preparation aid. Syllabus coverage estimates, past-paper groupings, generated practice questions, adaptive recommendations, and AI Viva or Mentor feedback may contain inaccuracies and do not replace official course materials, instructor guidance, or university grading.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            3. Optional External AI Processing
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            External AI processing remains disabled unless you explicitly enable it in Data &amp; Privacy. Daily usage quotas apply and external provider availability is not guaranteed.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            4. Account Export &amp; Deletion
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            You can export your account data or delete your account at any time from Profile &amp; Settings. Please review our{" "}
            <Link to="/privacy" className="font-semibold text-accent-text hover:underline">
              Privacy Policy
            </Link>{" "}
            for details on live deletion, deferred file cleanup, and operator backups.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            5. Contact Information
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            Operator &amp; Support Contact: <span className="font-medium text-text-primary">[Operator Name &amp; Email — Pending Owner Review]</span>.
          </p>
        </section>
      </GlassCard>
    </LegalPageLayout>
  );
}
