import Link from "next/link";

// Company details come from the environment (NEXT_PUBLIC_COMPANY_NAME etc.); until they're set, the pages say they're drafts.
export const CO = {
  name: process.env.NEXT_PUBLIC_COMPANY_NAME || "[Company name]",
  email: process.env.NEXT_PUBLIC_CONTACT_EMAIL || "[contact email]",
  address: process.env.NEXT_PUBLIC_COMPANY_ADDRESS || "[registered address]",
  grievance: process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER || "[Grievance Officer name]",
  updated: "12 November 2026",
};
const DRAFT = !process.env.NEXT_PUBLIC_COMPANY_NAME;

export default function Legal({ title, children }) {
  return (
    <div style={{ background: "var(--bg)", minHeight: "100vh" }}>
      <div style={{ maxWidth: 780, margin: "0 auto", padding: "32px 20px 64px", lineHeight: 1.65 }}>
        <p><Link href="/welcome" style={{ fontWeight: 800, color: "var(--text)" }}>Alaap</Link></p>
        {DRAFT && <div className="callout warn" style={{ margin: "16px 0" }}>Draft: company details aren't filled in yet, and this text must be
          reviewed by a lawyer before launch.</div>}
        <h1 style={{ margin: "18px 0 4px" }}>{title}</h1>
        <p className="muted small">Last updated {CO.updated} · {CO.name}</p>
        <div className="legal">{children}</div>
        <p className="small muted" style={{ marginTop: 40 }}>
          <Link href="/privacy">Privacy</Link> · <Link href="/terms">Terms</Link> · <Link href="/refunds">Refunds & cancellation</Link></p>
      </div>
      <style>{`.legal h2{margin:28px 0 8px;font-size:18px}.legal p,.legal li{font-size:15.5px}.legal ul{padding-left:20px}`}</style>
    </div>
  );
}
