package com.ease2k.review.dto;

import lombok.Data;

/**
 * 登录用户基本信息
 */
@Data
public class UserDTO {
    // 用户 ID
    private Long id;
    // 用户昵称
    private String nickName;
    // 用户头像
    private String icon;
}
