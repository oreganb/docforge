<?php
// Data protection notice (F-04). Readable without signing in.
// DRAFT: every TODO(Brian) item needs Brian's decision before this is final.
define('DF_AUTH_PUBLIC', true);
require_once __DIR__ . '/includes/bootstrap-page.php';

$pageTitle = 'Data protection notice';
$activeNav = 'privacy';
require __DIR__ . '/includes/header.php';
?>
<main class="df-about" id="view-privacy">
  <section class="df-about-section">
    <h1 class="h3">Data protection notice (draft)</h1>
    <p class="text-muted">This notice is a draft. Items marked TODO are not yet decided.</p>

    <h2>Who is responsible</h2>
    <p>Controller: TODO(Brian): name the controller (UCC school/unit, or another party) and its contact address.</p>
    <p>Data Protection Officer: TODO(Brian): DPO contact (for UCC: the Information Compliance Manager).</p>

    <h2>What DocForge processes</h2>
    <ul>
      <li><strong>Documents you upload</strong> to Forge Analyse, Forge Cite and Forge Redact, including any personal data they contain.</li>
      <li><strong>Forge Analyse reports</strong>: each report holds the full extracted text of the document, a summary, key phrases and references, and the original file name. Reports are kept in the library until deleted.</li>
      <li><strong>Job records</strong>: original file name, size, type, a fingerprint of the file, processing status and any error message.</li>
      <li><strong>Forge Cite and Forge Redact</strong>: files are processed on the server and deleted straight after. Nothing is saved to the library. Scanned PDFs on the Redact page are read in your browser and the extracted text is sent to the server.</li>
      <li><strong>Sign-in</strong>: your username and a session cookie (needed to keep you signed in and to protect forms).</li>
      <li><strong>Audit log</strong>: sign-in, sign-out, uploads, report views, downloads, merges and deletions are logged with username, time, IP address and report or job number (never document content), to keep the service secure.</li>
    </ul>

    <h2>Why, and on what legal basis</h2>
    <p>Purpose: TODO(Brian): state the purpose (for example, analysing work documents for the account holder).</p>
    <p>Legal basis: TODO(Brian): state the legal basis under GDPR Article 6 (and Article 9 if special category data may be uploaded).</p>

    <h2>Who receives it</h2>
    <p>No data is sent to AI services, analytics, advertising or CDN providers. All processing happens on the DocForge server.</p>
    <p>Hosting provider (processor): TODO(Brian): name the host, its location, and the transfer safeguards if outside the EEA.</p>

    <h2>How long it is kept</h2>
    <p>Uploaded originals for Forge Analyse are deleted after processing (temporary copies within one hour where the sweeper runs).</p>
    <p>Reports, job records and logs: TODO(Brian): retention periods from the UCC Records Retention Schedule.</p>

    <h2>Your rights</h2>
    <p>You can ask for access to, correction or erasure of your personal data, restriction of or objection to processing, and data portability.
       Contact: TODO(Brian): contact for requests. Requests are answered within one month.</p>
    <p>You can complain to the Data Protection Commission (www.dataprotection.ie).</p>

    <h2>Please do not upload</h2>
    <p>Until this notice is final and the service is approved, upload only public or synthetic documents. Do not upload documents about other people that you are not entitled to share.</p>
  </section>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
