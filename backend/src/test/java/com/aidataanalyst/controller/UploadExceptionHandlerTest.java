package com.aidataanalyst.controller;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.web.server.ResponseStatusException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;

class UploadExceptionHandlerTest {

    @Test
    void returnsClearPayloadTooLargeMessage() {
        UploadExceptionHandler handler = new UploadExceptionHandler("20MB");

        var response = handler.handleMaxUploadSizeExceeded(mock(MaxUploadSizeExceededException.class));

        assertEquals(HttpStatus.PAYLOAD_TOO_LARGE, response.getStatusCode());
        assertEquals(
                "Upload exceeds the configured multipart size limit. Maximum file size: 20MB.",
                response.getBody().get("message"));
    }

    @Test
    void preservesUploadStatusAndReturnsConsistentMessageBody() {
        UploadStatusExceptionHandler handler = new UploadStatusExceptionHandler();
        ResponseStatusException exception = new ResponseStatusException(
                HttpStatus.PAYLOAD_TOO_LARGE, "Dataset exceeds the supported profiling size limit.");

        var response = handler.handleUploadStatus(exception);

        assertEquals(HttpStatus.PAYLOAD_TOO_LARGE, response.getStatusCode());
        assertEquals("Dataset exceeds the supported profiling size limit.", response.getBody().get("message"));
    }
}
