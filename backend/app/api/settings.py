from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.models.models import AppSetting, User
from app.schemas.schemas import SettingOut, SettingUpdate
from app.services.audit import log_audit
from app.services.financial import get_default_fine, money

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=SettingOut)
def get_app_settings(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cfg = get_settings()
    return SettingOut(
        default_fixed_fine=get_default_fine(db, cfg.DEFAULT_FIXED_FINE),
        currency_code=cfg.CURRENCY_CODE,
        currency_symbol=cfg.CURRENCY_SYMBOL,
        app_name=cfg.APP_NAME,
        whatsapp_cloud_configured=cfg.whatsapp_cloud_configured,
    )


@router.put("", response_model=SettingOut)
def update_app_settings(
    payload: SettingUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cfg = get_settings()
    old_val = get_default_fine(db, cfg.DEFAULT_FIXED_FINE)
    new_val = money(payload.default_fixed_fine)

    setting = db.query(AppSetting).filter(AppSetting.key == "default_fixed_fine").first()
    if not setting:
        setting = AppSetting(
            key="default_fixed_fine",
            value=str(new_val),
            description="Default fixed fine applied once per missed installment.",
            updated_by_id=admin.id,
        )
        db.add(setting)
    else:
        setting.value = str(new_val)
        setting.updated_by_id = admin.id

    log_audit(
        db,
        actor=admin,
        action="update_settings",
        entity_type="settings",
        entity_id="default_fixed_fine",
        description=f"Updated default fixed fine from ₹{old_val} to ₹{new_val}.",
        old_values={"default_fixed_fine": str(old_val)},
        new_values={"default_fixed_fine": str(new_val)},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return SettingOut(
        default_fixed_fine=new_val,
        currency_code=cfg.CURRENCY_CODE,
        currency_symbol=cfg.CURRENCY_SYMBOL,
        app_name=cfg.APP_NAME,
        whatsapp_cloud_configured=cfg.whatsapp_cloud_configured,
    )
