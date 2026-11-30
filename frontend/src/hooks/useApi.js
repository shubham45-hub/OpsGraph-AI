import {
  useEffect,
  useState
} from "react";

import { getErrorMessage } from "../api/client";

export function useApi(fetcher) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError("");

    Promise.resolve()
      .then(() => fetcher())
      .then(response => {
        if (active) {
          setData(response.data);
        }
      })
      .catch(error => {
        if (active) {
          setError(getErrorMessage(error));
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [fetcher, version]);

  return {
    data,
    loading,
    error,
    reload: () => setVersion(v => v + 1)
  };
}