import Legal, { CO } from "../../lib/Legal";

export const metadata = { title: "Refunds & cancellation · Alaap" };

export default function Refunds() {
  return (
    <Legal title="Refunds & cancellation">
      <h2>Free trial</h2>
      <p>Every new business starts with a free trial. No payment details are needed, and nothing is charged when it ends.</p>
      <h2>Cancelling</h2>
      <p>You can stop paying at any time. Your plan simply runs until the end of the period you've paid for, and isn't renewed
        unless you pay again. Write to {CO.email} if you want your account and data deleted.</p>
      <h2>Refunds</h2>
      <ul>
        <li><b>Duplicate or mistaken payments</b> are refunded in full. Tell us within 30 days.</li>
        <li><b>If Alaap was unavailable</b> for a large part of a paid month because of a problem on our side, we'll refund or credit
          that month.</li>
        <li>Otherwise, payments for a period that has already started aren't refunded.</li>
      </ul>
      <p>Approved refunds go back to the original payment method within 7–10 working days of approval.</p>
      <h2>Contact</h2>
      <p>{CO.name}, {CO.address} · {CO.email}</p>
    </Legal>
  );
}
