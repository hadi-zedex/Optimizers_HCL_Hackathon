const rows = [
  [
    "Printer stuck offline",
    "Printing",
    "The Finance printer shows Offline on my laptop. My teammates can still print to it. My print jobs stay in the queue.",
  ],
  [
    "Outlook won’t sync",
    "Email",
    "New mail appears in webmail. Desktop Outlook shows Working Offline.",
  ],
  [
    "Monitor flickers",
    "Display",
    "My external monitor flickers when I connect it to the dock.",
  ],
  [
    "Shared drive missing",
    "Storage",
    "The team drive disappeared from File Explorer after sign-in.",
  ],
  [
    "Teams audio cuts out",
    "Meetings",
    "People hear gaps in my audio during team calls.",
  ],
  [
    "Laptop battery drains",
    "Hardware",
    "The battery runs down within an hour after a full charge.",
  ],
  [
    "Excel file won’t open",
    "Office apps",
    "Excel opens normally but closes when I open the expense workbook.",
  ],
  [
    "Dock display not detected",
    "Display",
    "The dock charges the laptop, but the external screen stays blank.",
  ],
  [
    "Wi-Fi keeps disconnecting",
    "Network",
    "My laptop drops the office Wi-Fi connection every few minutes.",
  ],
  [
    "Webcam unavailable",
    "Hardware",
    "The meeting app cannot find the built-in camera.",
  ],
  [
    "Calendar invites missing",
    "Email",
    "Two meeting invitations are missing from my desktop calendar.",
  ],
  [
    "Headset microphone is quiet",
    "Audio",
    "Colleagues can barely hear my USB headset microphone.",
  ],
  [
    "Scanner saves blank pages",
    "Printing",
    "The reception scanner creates blank PDFs.",
  ],
  [
    "Project folder is read-only",
    "Storage",
    "I can view the project files but cannot save my edits.",
  ],
  [
    "Laptop clock is incorrect",
    "System",
    "My laptop displays the wrong time after restarting.",
  ],
  [
    "Presentation font changed",
    "Office apps",
    "The slides show different fonts on the conference PC.",
  ],
  [
    "Bluetooth mouse disconnects",
    "Hardware",
    "The mouse stops responding after the laptop wakes up.",
  ],
  [
    "Mailbox search is slow",
    "Email",
    "Searching older messages takes several minutes.",
  ],
  [
    "Second screen is mirrored",
    "Display",
    "Both screens show the same content during presentations.",
  ],
  [
    "Meeting room speaker is silent",
    "Audio",
    "The room speaker is selected but plays no audio.",
  ],
];

export const tickets = rows.map(([title, category, description], index) => ({
  id: "IT-" + (1042 - index),
  title,
  category,
  description,
  status: "Open",
  priority: "Medium",
}));

export const procedures = {
  "IT-1042": {
    answer:
      "Open the Finance printer’s queue and check whether Use Printer Offline is selected. If it is, clear it and print a test page.",
    source: "Demo printer guide",
    followUp:
      "The verification step in the demo guide is to print a test page. If the job stays queued, record what happened for the service desk.",
  },
  "IT-1041": {
    answer:
      "In desktop Outlook, open Send/Receive and check Work Offline. If it is active, turn it off and check whether the inbox updates.",
    source: "Demo Outlook guide",
    followUp:
      "Check whether the Working Offline indicator disappears, then compare the newest message with webmail.",
  },
};
