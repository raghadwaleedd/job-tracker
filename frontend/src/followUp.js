export function followUpMailto(app) {
  const applied = new Date(`${app.date_applied}T00:00:00`).toLocaleDateString(undefined, {
    month: "long", day: "numeric", year: "numeric",
  });
  const subject = `Following up: ${app.job_title}`;
  const body =
    `Hello,\n\nI applied for the ${app.job_title} position at ${app.company_name} on ${applied} ` +
    `and wanted to follow up on the status of my application.\n\n` +
    `Thank you for your time.\n\nBest regards`;
  return `mailto:${app.contact_email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}