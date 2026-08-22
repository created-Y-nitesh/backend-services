// ==========================================================================
// Code.gs — Google Apps Script Web App
// Deploy as: Execute as Me, Anyone with access
// Handles: users, certifications, contacts
// ==========================================================================

const SHEETS = {
  USERS: "Users",
  CERTIFICATIONS: "Certifications",
  CONTACTS: "Contacts",
};

const ALLOWED_ACTIONS = [
  "add_user", "update_user", "disable_user",
  "add_certificate", "update_certificate", "delete_certificate",
  "add_contact",
];

// ── Entry point ───────────────────────────────────────────────────────────
function doPost(e) {
  try {
    var raw = JSON.parse(e.postData.contents);

    // Validate secret
    var secret = PropertiesService.getScriptProperties().getProperty("APPS_SCRIPT_SECRET");
    if (!secret || raw.secret !== secret) {
      return jsonResponse({ error: "Unauthorized" }, 401);
    }

    var action = raw.action;
    if (!ALLOWED_ACTIONS.includes(action)) {
      return jsonResponse({ error: "Unknown action: " + action }, 400);
    }

    var data = raw.data || {};
    var result;

    if (action === "add_user")          result = addUser(data);
    else if (action === "update_user")  result = updateUser(data);
    else if (action === "disable_user") result = disableUser(data);
    else if (action === "add_certificate")    result = addCertificate(data);
    else if (action === "update_certificate") result = updateCertificate(data);
    else if (action === "delete_certificate") result = deleteCertificate(data);
    else if (action === "add_contact")        result = addContact(data);

    return jsonResponse({ ok: true, result: result });
  } catch (err) {
    return jsonResponse({ error: err.message }, 500);
  }
}

// ── Users ─────────────────────────────────────────────────────────────────
function addUser(data) {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEETS.USERS) || ss.insertSheet(SHEETS.USERS);
  ensureUserHeaders(sheet);

  // Upsert: check if user_id exists
  var existing = findRow(sheet, 1, data.user_id);
  var row = [
    data.user_id, data.name, data.email,
    data.telegram_username || "", data.phone || "",
    data.company || "", data.country || "",
    data.registered_at || new Date().toISOString(),
    data.status || "active",
    data.last_updated || new Date().toISOString(),
  ];
  if (existing > 0) {
    sheet.getRange(existing, 1, 1, row.length).setValues([row]);
  } else {
    sheet.appendRow(row);
  }
  return "ok";
}

function updateUser(data) {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEETS.USERS);
  if (!sheet) return "sheet_not_found";
  var rowNum = findRow(sheet, 1, data.user_id);
  if (rowNum < 0) return addUser(data);
  var existing = sheet.getRange(rowNum, 1, 1, 10).getValues()[0];
  // Merge fields
  var row = [
    data.user_id || existing[0],
    data.name || existing[1],
    data.email || existing[2],
    data.telegram_username !== undefined ? data.telegram_username : existing[3],
    data.phone !== undefined ? data.phone : existing[4],
    data.company !== undefined ? data.company : existing[5],
    data.country !== undefined ? data.country : existing[6],
    existing[7], // registered_at unchanged
    data.status || existing[8],
    data.last_updated || new Date().toISOString(),
  ];
  sheet.getRange(rowNum, 1, 1, row.length).setValues([row]);
  return "ok";
}

function disableUser(data) {
  return updateUser({ user_id: data.user_id, status: "disabled" });
}

function ensureUserHeaders(sheet) {
  if (sheet.getLastRow() === 0) {
    sheet.appendRow([
      "User ID", "Name", "Email", "Telegram", "Phone",
      "Company", "Country", "Registered At", "Status", "Last Updated"
    ]);
  }
}

// ── Certifications ────────────────────────────────────────────────────────
function addCertificate(data) {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEETS.CERTIFICATIONS) || ss.insertSheet(SHEETS.CERTIFICATIONS);
  ensureCertHeaders(sheet);

  var existing = findRow(sheet, 1, data.id);
  var row = buildCertRow(data);
  if (existing > 0) {
    sheet.getRange(existing, 1, 1, row.length).setValues([row]);
  } else {
    sheet.appendRow(row);
  }
  return "ok";
}

function updateCertificate(data) {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEETS.CERTIFICATIONS);
  if (!sheet) return "sheet_not_found";
  var cert_id = data.cert_id || data.id;
  var rowNum = findRow(sheet, 1, cert_id);
  if (rowNum < 0) return "not_found";
  var existingRow = sheet.getRange(rowNum, 1, 1, 15).getValues()[0];
  // Merge
  var merged = {
    id: cert_id,
    title: data.title || existingRow[1],
    issuer: data.issuer || existingRow[2],
    description: data.description !== undefined ? data.description : existingRow[3],
    issue_date: data.issue_date || existingRow[4],
    credential_id: data.credential_id !== undefined ? data.credential_id : existingRow[5],
    credential_url: data.credential_url !== undefined ? data.credential_url : existingRow[6],
    image_url: data.image_url !== undefined ? data.image_url : existingRow[7],
    verification_url: data.verification_url !== undefined ? data.verification_url : existingRow[8],
    category: data.category || existingRow[9],
    featured: data.featured !== undefined ? data.featured : existingRow[10],
    display_order: data.display_order !== undefined ? data.display_order : existingRow[11],
    status: data.status || existingRow[12],
    created_at: existingRow[13],
    updated_at: data.updated_at || new Date().toISOString(),
  };
  var row = buildCertRow(merged);
  sheet.getRange(rowNum, 1, 1, row.length).setValues([row]);
  return "ok";
}

function deleteCertificate(data) {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEETS.CERTIFICATIONS);
  if (!sheet) return "sheet_not_found";
  var cert_id = data.cert_id || data.id;
  var rowNum = findRow(sheet, 1, cert_id);
  if (rowNum < 0) return "not_found";
  sheet.deleteRow(rowNum);
  return "ok";
}

function buildCertRow(data) {
  return [
    data.id, data.title || "", data.issuer || "",
    data.description || "", data.issue_date || "",
    data.credential_id || "", data.credential_url || "",
    data.image_url || "", data.verification_url || "",
    data.category || "", String(data.featured || false),
    data.display_order || 0, data.status || "active",
    data.created_at || new Date().toISOString(),
    data.updated_at || new Date().toISOString(),
  ];
}

function ensureCertHeaders(sheet) {
  if (sheet.getLastRow() === 0) {
    sheet.appendRow([
      "Certificate ID", "Title", "Issuer", "Description", "Issue Date",
      "Credential ID", "Credential URL", "Image URL", "Verification URL",
      "Category", "Featured", "Display Order", "Status", "Created At", "Updated At"
    ]);
  }
}

// ── Contacts ──────────────────────────────────────────────────────────────
function addContact(data) {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEETS.CONTACTS) || ss.insertSheet(SHEETS.CONTACTS);
  if (sheet.getLastRow() === 0) {
    sheet.appendRow(["Contact ID", "Name", "Email", "Subject", "Message", "Telegram", "Submitted At"]);
  }
  sheet.appendRow([
    data.contact_id || "", data.name || "", data.email || "",
    data.subject || "", data.message || "", data.telegram || "",
    data.submitted_at || new Date().toISOString(),
  ]);
  return "ok";
}

// ── Utilities ─────────────────────────────────────────────────────────────
function findRow(sheet, col, value) {
  var data = sheet.getDataRange().getValues();
  for (var i = 1; i < data.length; i++) { // skip header row
    if (String(data[i][col - 1]) === String(value)) {
      return i + 1; // 1-indexed sheet row
    }
  }
  return -1;
}

function jsonResponse(data, code) {
  var output = ContentService.createTextOutput(JSON.stringify(data));
  output.setMimeType(ContentService.MimeType.JSON);
  return output;
}
