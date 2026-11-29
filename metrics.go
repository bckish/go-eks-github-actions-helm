package main

import (
	"fmt"
	"net/http"
	"sort"
	"strconv"
	"sync"
	"time"
)

type metricKey struct {
	route string
	code  int
}

type metricValue struct {
	count   uint64
	seconds float64
}

type statusWriter struct {
	http.ResponseWriter
	code int
}

func (w *statusWriter) WriteHeader(code int) {
	if w.code != 0 {
		return
	}
	w.code = code
	w.ResponseWriter.WriteHeader(code)
}

func (w *statusWriter) Write(p []byte) (int, error) {
	if w.code == 0 {
		w.WriteHeader(http.StatusOK)
	}
	return w.ResponseWriter.Write(p)
}

func instrument(next http.Handler) http.Handler {
	var mu sync.Mutex
	values := map[metricKey]metricValue{}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodGet && r.URL.Path == "/metrics" {
			mu.Lock()
			defer mu.Unlock()
			w.Header().Set("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
			keys := make([]metricKey, 0, len(values))
			for k := range values {
				keys = append(keys, k)
			}
			sort.Slice(keys, func(i, j int) bool {
				if keys[i].route == keys[j].route {
					return keys[i].code < keys[j].code
				}
				return keys[i].route < keys[j].route
			})
			fmt.Fprint(w, "# TYPE go_api_http_requests_total counter\n")
			for _, k := range keys {
				fmt.Fprintf(w, "go_api_http_requests_total{route=%q,code=%q} %d\n", k.route, strconv.Itoa(k.code), values[k].count)
			}
			fmt.Fprint(w, "# TYPE go_api_http_request_duration_seconds_sum counter\n")
			for _, k := range keys {
				fmt.Fprintf(w, "go_api_http_request_duration_seconds_sum{route=%q,code=%q} %g\n", k.route, strconv.Itoa(k.code), values[k].seconds)
			}
			return
		}
		started := time.Now()
		route := "other"
		if r.URL.Path == "/healthz" || r.URL.Path == "/readyz" || r.URL.Path == "/version" {
			route = r.URL.Path
		}
		recorder := &statusWriter{ResponseWriter: w}
		next.ServeHTTP(recorder, r)
		if recorder.code == 0 {
			recorder.code = http.StatusOK
		}
		key := metricKey{route, recorder.code}
		mu.Lock()
		value := values[key]
		value.count++
		value.seconds += time.Since(started).Seconds()
		values[key] = value
		mu.Unlock()
	})
}
