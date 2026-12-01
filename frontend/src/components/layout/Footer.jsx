export default function Footer() {
  return (
    <footer className="border-t border-slate-200
      dark:border-slate-800 bg-white dark:bg-slate-950
      px-4 py-4">
      <div className="flex flex-wrap items-center justify-center
        gap-x-6 gap-y-2 text-xs text-slate-500 md:justify-between">
        <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">
          OpsGraph AI
        </p>

        <p>Agentic AI-Powered Incident Management Platform</p>

        <p>
          © {new Date().getFullYear()} OpsGraph AI. All rights reserved.
        </p>

        <p className="inline-flex items-center gap-1">
          Designed &amp; Developed by
          <a
            href="https://www.linkedin.com/in/shubham-kumar-91a7281a6/"
            target="_blank"
            rel="noopener noreferrer"
            className="font-semibold text-blue-600 dark:text-blue-400 hover:underline"
          >
            Shubham Kumar
          </a>
        </p>
      </div>
    </footer>
  );
}