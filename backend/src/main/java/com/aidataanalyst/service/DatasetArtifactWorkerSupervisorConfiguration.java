package com.aidataanalyst.service;

import org.springframework.boot.autoconfigure.condition.ConditionalOnMissingBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class DatasetArtifactWorkerSupervisorConfiguration {

    @Bean
    @ConditionalOnMissingBean(DatasetArtifactWorkerSupervisor.class)
    DatasetArtifactWorkerSupervisor unavailableDatasetArtifactWorkerSupervisor() {
        return DatasetArtifactWorkerSupervisor.unavailable();
    }
}
