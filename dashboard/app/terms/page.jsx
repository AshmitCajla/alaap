import Legal, { CO } from "../../lib/Legal";

export const metadata = { title: "Terms of service · Alaap" };

export default function Terms() {
  return (
    <Legal title="Terms of service">
      <p>These terms are between {CO.name} ("we") and the business that signs up for Alaap ("you"). By using Alaap you agree to them.</p>
      <h2>The service</h2>
      <p>Alaap answers your customers' calls, WhatsApp messages and web chats using AI, books appointments, takes orders, and
        sends messages on your behalf, using the information you give it (services, prices, timings, policies). You're
        responsible for keeping that information accurate.</p>
      <h2>AI assistant</h2>
      <p>Alaap is software and can make mistakes. It reads bookings and orders back to customers and saves them only after a clear
        yes, and it tells you about anything it can't handle, but you remain responsible for your business and your dealings with
        customers. Alaap always tells customers it is an AI if asked, and tells callers that calls are recorded.</p>
      <h2>Your customers' data</h2>
      <p>You allow us to process your customers' data to provide the service, as described in our privacy policy. You'll use
        Alaap's messages only for your own customers, in line with WhatsApp's and TRAI's rules, and won't send offers to anyone
        who has opted out.</p>
      <h2>Plans and payment</h2>
      <p>New businesses get a free trial. After it ends, the service continues on a paid monthly plan, paid in advance through our
        payment partner. Prices are shown on the Plan & billing page and include the stated call minutes. Taxes are extra where
        applicable.</p>
      <h2>Acceptable use</h2>
      <p>Don't use Alaap for anything illegal, misleading or abusive, to impersonate someone else, or to send spam.</p>
      <h2>Availability and liability</h2>
      <p>We work to keep Alaap running but can't promise it will never be interrupted, including when our providers (phone, WhatsApp,
        speech, AI) have outages. To the extent the law allows, our total liability is limited to the fees you paid us in the
        three months before the claim, and we're not liable for indirect losses such as lost profit.</p>
      <h2>Ending the service</h2>
      <p>You can stop at any time; see the refunds and cancellation policy. We may suspend accounts that break these terms or don't pay.</p>
      <h2>Law</h2>
      <p>These terms are governed by the laws of India. Contact: {CO.email}.</p>
    </Legal>
  );
}
