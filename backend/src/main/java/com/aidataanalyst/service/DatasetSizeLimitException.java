package com.aidataanalyst.service;

public class DatasetSizeLimitException extends IllegalArgumentException {

    public DatasetSizeLimitException(String message) {
        super(message);
    }
}
