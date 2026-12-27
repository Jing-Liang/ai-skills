from .bilibili import BilibiliUploader
from .xiaohongshu import XiaohongshuUploader
from .douyin import DouyinUploader
from .shipinhao import ShipinhaoUploader
from .jike import JikeUploader

UPLOADER_REGISTRY = {
    "bilibili": BilibiliUploader,
    "xiaohongshu": XiaohongshuUploader,
    "douyin": DouyinUploader,
    "shipinhao": ShipinhaoUploader,
    "jike": JikeUploader,
}
