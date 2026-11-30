import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="panel text-center">
      <h2 className="text-5xl font-bold">
        404
      </h2>

      <p className="my-5">
        The requested page does not exist.
      </p>

      <Link to="/" className="btn-primary">
        Return to Dashboard
      </Link>
    </div>
  );
}