import Legal, { CO } from "../../lib/Legal";

export const metadata = { title: "Privacy policy · Alaap" };

export default function Privacy() {
  return (
    <Legal title="Privacy policy">
      <p>Alaap is an AI receptionist that answers phone calls, WhatsApp messages and web chats on behalf of small businesses
        ("shops"). This policy explains what we collect, why, who we share it with and what you can do about it. It is written
        with India's Digital Personal Data Protection Act, 2023 in mind.</p>
      <h2>Who we are</h2>
      <p>{CO.name}, {CO.address}. For anything about your data, write to {CO.email}.</p>
      <h2>What we collect</h2>
      <ul>
        <li><b>From customers who call or message a shop:</b> phone number, name if you give it, what you say or type (call audio is
          converted to text; transcripts are stored), and what you book or order (service, time, items, delivery address).</li>
        <li><b>From shop owners and staff:</b> name, email, mobile number, business details, prices and timings, and payment records
          for the Alaap plan.</li>
        <li><b>Technical data:</b> IP address and basic logs, used to keep the service secure and working.</li>
      </ul>
      <h2>Why we use it</h2>
      <ul>
        <li>To answer your call or message, make or change your booking or order, and send confirmations and reminders.</li>
        <li>To tell the shop owner about your booking, order, complaint or request for a callback.</li>
        <li>To send follow-ups such as a feedback request after a visit. Offers are sent only if you haven't opted out; reply STOP at
          any time and we won't send you offers again.</li>
        <li>To keep the service safe, fix problems, and meet legal obligations.</li>
      </ul>
      <p>Calls are recorded and transcribed, and callers are told this at the start of each call. Callers are always told they
        are speaking with an AI assistant if they ask.</p>
      <h2>Who we share it with</h2>
      <p>The shop you contacted sees your conversation and booking details. We use these service providers to run Alaap, each
        only for that purpose: Gnani.ai (speech recognition and voice), Google (AI language model), Meta (WhatsApp messages),
        Exotel (phone calls), Razorpay (payments) and our hosting provider. We don't sell personal data.</p>
      <h2>How long we keep it</h2>
      <p>Conversation transcripts are deleted automatically after a fixed period set by the shop (180 days by default). Shops can
        delete all transcripts at any time. Booking, order and payment records are kept as long as needed for the shop's records
        and the law.</p>
      <h2>Your rights</h2>
      <p>You can ask for a copy of your data, ask us to correct or delete it, withdraw consent for offers (reply STOP), and
        nominate someone to act for you. Write to {CO.email}. If you're not satisfied, contact our Grievance Officer,
        {" "}{CO.grievance}, at {CO.email}; we aim to reply within 7 days. You may also complain to the Data Protection Board of India.</p>
      <h2>Security</h2>
      <p>Data is sent over encrypted connections, each shop's data is kept separate, and access is limited to people who need it.
        If a breach affects you, we'll tell you and the authorities as the law requires.</p>
      <h2>Changes</h2>
      <p>We'll post any changes here and update the date above.</p>
    </Legal>
  );
}
