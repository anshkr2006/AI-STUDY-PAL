import { FileText } from "lucide-react";
import { Link } from "react-router-dom";
import { LegalPageLayout } from "../components/LegalPageLayout";
import { GlassCard } from "../components/ui";

const LAST_UPDATED = "December 31, 2026";
const SUPPORT_EMAIL = "aistudypal.support@gmail.com";
const WEBSITE_URL = "https://ai-study-pal-production.up.railway.app";

export function TermsOfUsePage() {
  return (
    <LegalPageLayout>
      <GlassCard className="p-6 sm:p-8 space-y-6">
        <div className="space-y-2.5 border-b border-border-token pb-5">
          <div className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3 py-1 text-xs font-semibold text-accent-text">
            <FileText className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Last Updated: {LAST_UPDATED}</span>
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-text-primary">
            Terms of Use
          </h1>
          <p className="text-sm text-text-muted leading-relaxed">
            By accessing or using <strong className="text-text-primary">AI Study Pal</strong> (operated by{" "}
            <strong className="text-text-primary">Ansh Kumar</strong> at{" "}
            <a
              href={WEBSITE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-accent-text hover:underline break-all"
            >
              {WEBSITE_URL}
            </a>
            ), you agree to these Terms of Use.
          </p>
        </div>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            1. Temporary Public Beta &amp; Service Availability
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            AI Study Pal is provided on an &ldquo;as-is&rdquo; and &ldquo;as-available&rdquo; basis as a temporary public beta and portfolio showcase on free-tier hosting. Uptime, response speed, and long-term data availability are not guaranteed, and features or access may be modified, paused, or discontinued at any time without prior notice. Always keep your own backup copies of important study materials.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            2. Acceptable Use &amp; Account Responsibilities
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            You are responsible for keeping your login credentials secure and for all activity under your account. You must not attempt to bypass authentication, CSRF protections, rate limits, storage quotas, or user-isolation controls, nor upload malicious files or use automated scripts to abuse the service.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            3. Educational Purpose &amp; AI Accuracy Limitations
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            AI Study Pal is an independent exam preparation aid. Syllabus coverage estimates, past-paper groupings, generated practice questions, adaptive mastery recommendations, mock exam scores, and AI Viva or Mentor feedback (whether generated locally or via optional Google Gemini) may contain errors or omissions and do not replace official course materials, instructor guidance, or university grading.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            4. Academic Integrity
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            You agree to use AI Study Pal strictly for lawful personal learning and exam preparation in compliance with your school or university&apos;s academic integrity rules. You may not use the platform to cheat on live assessments, exams, or graded coursework.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            5. Uploaded Material Ownership &amp; Permissions
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            You retain ownership of the study PDFs and content you upload, and you confirm that you have the necessary rights or permission to upload and process them for personal study. You grant AI Study Pal only the limited technical permission required to store, extract text from, and process your files to provide features for your account.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            6. Usage Quotas &amp; Optional External AI
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            Per-user storage limits (50 MB for registered users; 15 MB for Guest Demo), upload size limits (20 MB registered; up to 3 personal PDFs at 5 MB each in Guest Demo), email sending caps, and API rate limits apply. Optional Google Gemini processing remains disabled unless you explicitly enable it in Data &amp; Privacy, and daily usage quotas apply without guarantee of external provider availability.
          </p>
        </section>

        <section className="space-y-1.5">
          <h2 className="font-display text-base sm:text-lg font-bold text-text-primary">
            7. Account Deletion &amp; Support Contact
          </h2>
          <p className="text-sm text-text-muted leading-relaxed">
            You may export your data or permanently delete your account at any time from Profile &amp; Settings. Please review our{" "}
            <Link to="/privacy" className="font-semibold text-accent-text hover:underline">
              Privacy Policy
            </Link>{" "}
            for details on data handling and deletion. For questions or support, contact <strong className="text-text-primary">Ansh Kumar</strong> at{" "}
            <a
              href={`mailto:${SUPPORT_EMAIL}`}
              className="font-semibold text-accent-text hover:underline"
            >
              {SUPPORT_EMAIL}
            </a>
            .
          </p>
        </section>
      </GlassCard>
    </LegalPageLayout>
  );
}
