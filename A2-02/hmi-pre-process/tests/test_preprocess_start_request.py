from api.v2.schemas.preprocess import PreProcessStartRequest


def test_pre_process_start_request_shape():
    body = PreProcessStartRequest.model_validate(
        {
            "episodeId": 1,
            "localPath": "/data/hmi/records/episode_1",
            "beginTime": 1740643200,
            "endTime": 1740646800,
            "countdownEndTime": 1740645000,
            "taskId": 1,
            "jobId": 1,
            "text": "hello",
        }
    )
    assert body.episodeId == 1
    assert body.localPath
    assert body.beginTime is not None

