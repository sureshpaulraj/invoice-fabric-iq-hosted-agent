Fabric IQ ontology and Data Agent
================================

In the Fabric workspace, open the refreshed **Invoice Operations Demo** semantic
model and select **Generate Ontology**. Name it **Invoice_Operations_Ontology**.
This keeps the binding to the semantic model created in your own workspace.

Confirm these entities and their keys:

* Supplier: Supplier ID
* Purchase Order: PO Number
* Purchase Order Line: PO Line ID
* Invoice: Invoice Number
* Invoice Line: Invoice Line ID
* Invoice Exception: Exception ID

The five active relationships run from invoice to supplier, invoice to PO, PO
line to PO, invoice line to invoice, and invoice exception to invoice. The two
inactive semantic model relationships (matched PO line and affected invoice
line) avoid ambiguous filter paths. The source model also provides measures for
invoice count, invoiced and held totals, off-PO amount, and open exceptions.

Create a Fabric Data Agent named **Invoice Operations Data Agent**. Add the
ontology as its data source and leave unrelated sources out. Test it with:

    Why is invoice INV-4471 on hold? Identify the PO, off-PO amount, and owner.

Expected: ``PO-88213``; ``$2,440`` in standing desks on invoice line
``INV-4471-2``; the **Buyer** must approve the pending PO amendment or resolve
the unmatched line with Accounts Payable before payment.

Publish the agent to Fabric using this description, with Microsoft Copilot
publication left off:

    Read-only demo agent that answers questions about synthetic invoices,
    purchase orders, line matches, and payment holds using the Invoice Operations
    ontology. It does not approve invoices or modify data.

The ontology and published Data Agent are recreated through these portal steps;
the repository does not include exports or IDs from an existing tenant.
