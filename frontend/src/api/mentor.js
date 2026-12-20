import { ApiError, apiRequest, fetchCsrfToken } from "./client";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export function getMentorStatus() {
  return apiRequest("/api/mentor/status");
}

export function listMentorConversations(subjectId = null) {
  const qs = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";
  return apiRequest(`/api/mentor/conversations${qs}`);
}

export function createMentorConversation({
  subjectId = null,
  title = "New conversation",
  languagePreference = "auto",
} = {}) {
  return apiRequest("/api/mentor/conversations", {
    method: "POST",
    body: {
      subject_id: subjectId,
      title,
      language_preference: languagePreference,
    },
  });
}

export function getMentorConversation(conversationId) {
  return apiRequest(`/api/mentor/conversations/${conversationId}`);
}

export function updateMentorConversation(conversationId, patch) {
  return apiRequest(`/api/mentor/conversations/${conversationId}`, {
    method: "PATCH",
    body: patch,
  });
}

export function deleteMentorConversation(conversationId) {
  return apiRequest(`/api/mentor/conversations/${conversationId}`, {
    method: "DELETE",
  });
}

export function previewMentorContext(conversationId, query) {
  return apiRequest(`/api/mentor/conversations/${conversationId}/context-preview`, {
    method: "POST",
    body: { query },
  });
}

export function stopMentorMessage(conversationId, messageId, partialContent = "") {
  return apiRequest(
    `/api/mentor/conversations/${conversationId}/messages/${messageId}/stop`,
    {
      method: "POST",
      body: { partial_content: partialContent },
    }
  );
}

async function consumeSseStream(path, body, { signal, onEvent }) {
  const csrfToken = await fetchCsrfToken();
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": csrfToken,
      Accept: "text/event-stream",
    },
    body: JSON.stringify(body),
    signal,
  });

  if (!response.ok) {
    let errMsg = `Request failed with status ${response.status}.`;
    try {
      const data = await response.json();
      if (data?.error) errMsg = data.error;
    } catch {
      // ignore non-json error body
    }
    throw new ApiError(errMsg, response.status);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new ApiError("Streaming is not supported by this browser.", 500);
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let receivedDone = false;

  const dispatchBlock = (rawBlock) => {
    let eventName = "message";
    const dataLines = [];
    for (const line of rawBlock.split("\n")) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (!dataLines.length) return;
    try {
      const parsed = JSON.parse(dataLines.join("\n"));
      if (eventName === "done") receivedDone = true;
      onEvent(eventName, parsed);
    } catch {
      // ignore malformed chunk
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");

    let sepIndex;
    while ((sepIndex = buffer.indexOf("\n\n")) !== -1) {
      const rawBlock = buffer.slice(0, sepIndex);
      buffer = buffer.slice(sepIndex + 2);
      dispatchBlock(rawBlock);
    }
  }

  // Flush any trailing buffered event at EOF
  const tail = buffer.trim();
  if (tail) {
    dispatchBlock(tail);
  }

  return { receivedDone };
}

export function streamMentorMessage(
  conversationId,
  { content, useExternalAi = true, externalConsent = false },
  { signal, onEvent }
) {
  return consumeSseStream(
    `/api/mentor/conversations/${conversationId}/messages`,
    {
      content,
      use_external_ai: useExternalAi,
      external_consent: externalConsent,
    },
    { signal, onEvent }
  );
}

export function retryMentorMessage(
  conversationId,
  messageId,
  { useExternalAi = true, externalConsent = false },
  { signal, onEvent }
) {
  return consumeSseStream(
    `/api/mentor/conversations/${conversationId}/messages/${messageId}/retry`,
    {
      use_external_ai: useExternalAi,
      external_consent: externalConsent,
    },
    { signal, onEvent }
  );
}

export function continueMentorMessage(
  conversationId,
  messageId,
  { externalConsent = false },
  { signal, onEvent }
) {
  return consumeSseStream(
    `/api/mentor/conversations/${conversationId}/messages/${messageId}/continue`,
    {
      external_consent: externalConsent,
    },
    { signal, onEvent }
  );
}
