# SmartSchool — competitive gap and live guardian workspace

Reference: [Fedena school ERP feature overview](https://fedena.com/feature-tour) and [Fedena parent/student mobile portal](https://support.fedena.com/support/solutions/articles/98929-fedena-mobile-app-user-guide-for-parents-students).

SmartSchool already includes admissions, academic setup, attendance, examinations, finance, learning, library, transport, payroll, HR, activities, communication, documents and workflow modules. Presence of modules does not establish end-to-end integration or live operational acceptance.

## Added
`GET /api/dashboard/parent/me` uses authenticated tenant and user identity to locate one active linked guardian. It returns active linked students, attendance marks over the previous 30 calendar days (not unique attendance days), outstanding active invoices and balances, and up to 20 latest published result rows per child. Each link's academic and finance permissions gate the corresponding fields. It rejects unlinked accounts and does not accept a guardian/student/tenant ID from the client. The old parent dashboard ID endpoint also enforces ownership (except explicit authorized platform scope), active links and finance permission. No new database columns. Deploy the companion React PR only with the API.

The companion portal shows real data without fabricated sample children; the old fictional experience is available only in explicit mock mode.

## Next
- Guardian-scoped transport, library and assignment views using actual permissions, fee-payment connection with verified callbacks, parent-teacher meeting appointment workflow and calendar export.
- Hostel/boarding, alumni and admissions public access should be implemented only after confirming target schools' needs and checking existing module capabilities.
- Validate mobile and external notifications, reports and school policies against live identity and a restored staging database before use.
